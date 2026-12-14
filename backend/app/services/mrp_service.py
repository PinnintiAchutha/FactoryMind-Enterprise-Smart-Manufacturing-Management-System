"""Material Requirements Planning (MRP) explosion and BOM costing service."""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.inventory import InventoryItem, PurchaseOrder, PurchaseOrderItem, RawMaterial, Warehouse
from app.models.mrp import BOMItem, BillOfMaterials, MRPRecommendation, MRPRun
from app.models.production import ProductionOrder


def compute_bom_unit_cost(bom: BillOfMaterials) -> float:
    """Compute material cost per finished unit including scrap allowance."""
    total = 0.0
    for line in bom.items:
        mat = line.raw_material
        if not mat:
            continue
        effective_qty = line.quantity_per_unit * (1.0 + line.scrap_allowance_pct / 100.0)
        total += effective_qty * mat.unit_cost
    return round(total, 2)


def execute_mrp_explosion(
    db: Session,
    *,
    factory_id: Optional[int] = None,
    horizon_days: int = 14,
    created_by: str = "system",
) -> MRPRun:
    """Explode active BOMs across open production orders and compute net material shortages."""
    now = datetime.now(timezone.utc)
    horizon_end = now + timedelta(days=horizon_days)

    order_q = db.query(ProductionOrder).filter(
        ProductionOrder.status.in_(["planned", "scheduled", "in_progress"])
    )
    if factory_id:
        order_q = order_q.filter(ProductionOrder.factory_id == factory_id)

    open_orders = [
        o
        for o in order_q.all()
        if (o.due_date if o.due_date.tzinfo else o.due_date.replace(tzinfo=timezone.utc)) <= horizon_end
    ]

    # Map active BOM per product
    active_boms = (
        db.query(BillOfMaterials)
        .options(joinedload(BillOfMaterials.items).joinedload(BOMItem.raw_material))
        .filter(BillOfMaterials.is_active.is_(True))
        .all()
    )
    bom_by_product: Dict[int, BillOfMaterials] = {b.product_id: b for b in active_boms}

    gross_by_material: Dict[int, float] = {}
    for order in open_orders:
        remaining = max(0, order.target_quantity - order.completed_quantity)
        if remaining == 0:
            continue
        bom = bom_by_product.get(order.product_id)
        if not bom:
            continue
        yield_factor = max(bom.yield_pct / 100.0, 0.1)
        for item in bom.items:
            qty_with_scrap = item.quantity_per_unit * (1.0 + item.scrap_allowance_pct / 100.0)
            req = (remaining * qty_with_scrap) / yield_factor
            gross_by_material[item.raw_material_id] = gross_by_material.get(item.raw_material_id, 0.0) + req

    # Compute available warehouse stock (optionally filtered by factory warehouses)
    inv_q = db.query(InventoryItem).join(Warehouse)
    if factory_id:
        inv_q = inv_q.filter(Warehouse.factory_id == factory_id)
    stock_by_material: Dict[int, float] = {}
    for inv in inv_q.all():
        free_qty = max(0.0, inv.quantity_on_hand - inv.reserved_quantity)
        stock_by_material[inv.raw_material_id] = stock_by_material.get(inv.raw_material_id, 0.0) + free_qty

    # Compute open PO incoming quantities
    open_pos = (
        db.query(PurchaseOrder)
        .options(joinedload(PurchaseOrder.items))
        .filter(PurchaseOrder.status.in_(["draft", "ordered"]))
        .all()
    )
    on_order_by_material: Dict[int, float] = {}
    for po in open_pos:
        for line in po.items:
            on_order_by_material[line.raw_material_id] = (
                on_order_by_material.get(line.raw_material_id, 0.0) + line.quantity
            )

    run = MRPRun(
        run_code=f"MRP-{now.strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}",
        factory_id=factory_id,
        horizon_days=horizon_days,
        status="completed",
        orders_analyzed=len(open_orders),
        total_shortages=0,
        estimated_procurement_cost=0.0,
        created_by=created_by,
    )
    db.add(run)
    db.flush()

    shortage_count = 0
    total_cost = 0.0
    materials = {m.id: m for m in db.query(RawMaterial).all()}

    for mat_id, gross in sorted(gross_by_material.items()):
        mat = materials.get(mat_id)
        if not mat:
            continue
        available = stock_by_material.get(mat_id, 0.0)
        on_order = on_order_by_material.get(mat_id, 0.0)
        net_shortage = max(0.0, (gross + mat.safety_stock) - (available + on_order))
        suggested_qty = round(max(net_shortage, mat.reorder_point) if net_shortage > 0 else 0.0, 2)
        est_cost = round(suggested_qty * mat.unit_cost, 2)
        if net_shortage > 0:
            shortage_count += 1
            total_cost += est_cost

        db.add(
            MRPRecommendation(
                mrp_run_id=run.id,
                raw_material_id=mat_id,
                gross_requirement=round(gross, 2),
                available_stock=round(available, 2),
                on_order_qty=round(on_order, 2),
                net_shortage=round(net_shortage, 2),
                suggested_order_qty=suggested_qty,
                recommended_supplier_id=mat.supplier_id,
                estimated_cost=est_cost,
                status="open" if net_shortage > 0 else "covered",
            )
        )

    run.total_shortages = shortage_count
    run.estimated_procurement_cost = round(total_cost, 2)
    db.flush()
    return run


def convert_recommendation_to_po(
    db: Session,
    rec: MRPRecommendation,
    *,
    warehouse_id: int,
    supplier_id: Optional[int] = None,
    notes: Optional[str] = None,
) -> PurchaseOrder:
    """Convert an open MRP shortage recommendation into an active PurchaseOrder."""
    if rec.status == "po_created" and rec.purchase_order_id:
        raise ValueError("Purchase order already generated for this MRP recommendation")
    if rec.suggested_order_qty <= 0:
        raise ValueError("No shortage quantity requires procurement")

    target_supplier_id = supplier_id or rec.recommended_supplier_id
    if not target_supplier_id:
        raise ValueError("Supplier ID is required when material has no default supplier")

    mat = db.query(RawMaterial).filter(RawMaterial.id == rec.raw_material_id).first()
    unit_cost = mat.unit_cost if mat else 10.0
    lead_days = mat.supplier.lead_time_days if (mat and mat.supplier) else 7

    now = datetime.now(timezone.utc)
    po = PurchaseOrder(
        po_number=f"PO-MRP-{now.strftime('%y%m%d')}-{uuid.uuid4().hex[:4].upper()}",
        supplier_id=target_supplier_id,
        warehouse_id=warehouse_id,
        status="ordered",
        total_amount=round(rec.suggested_order_qty * unit_cost, 2),
        expected_delivery=now + timedelta(days=lead_days),
        notes=notes or f"Generated from MRP Recommendation #{rec.id}",
    )
    db.add(po)
    db.flush()
    db.add(
        PurchaseOrderItem(
            purchase_order_id=po.id,
            raw_material_id=rec.raw_material_id,
            quantity=rec.suggested_order_qty,
            unit_cost=unit_cost,
        )
    )
    rec.status = "po_created"
    rec.purchase_order_id = po.id
    db.flush()
    return po
