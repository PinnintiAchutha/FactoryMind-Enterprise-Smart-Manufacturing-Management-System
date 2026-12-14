"""Manufacturing cost accounting, budget variance, and order profitability analytics."""

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.customers import CustomerOrder
from app.models.finance import CostCenter, ManufacturingCostEntry, ProductionBudget
from app.models.inventory import PurchaseOrder
from app.models.machines import MaintenanceRecord
from app.models.organization import AttendanceRecord, Employee
from app.models.production import ProductionOrder


def compute_financial_summary(db: Session, factory_id: Optional[int] = None) -> Dict[str, Any]:
    """Aggregate operational financials, cost breakdown, and budget variance."""
    cc_q = db.query(CostCenter)
    if factory_id:
        cc_q = cc_q.filter(CostCenter.factory_id == factory_id)
    cost_centers = cc_q.all()
    cc_ids = {c.id for c in cost_centers}

    entries = [
        e
        for e in db.query(ManufacturingCostEntry).all()
        if not factory_id or e.cost_center_id in cc_ids
    ]
    budgets = [
        b
        for b in db.query(ProductionBudget).all()
        if not factory_id or b.cost_center_id in cc_ids
    ]

    # Operational costs from domain tables
    cust_orders = db.query(CustomerOrder).filter(CustomerOrder.status != "cancelled").all()
    recognized_revenue = sum(o.total_amount for o in cust_orders)

    po_spend = sum(p.total_amount for p in db.query(PurchaseOrder).filter(PurchaseOrder.status != "cancelled").all())
    maint_spend = sum(m.cost for m in db.query(MaintenanceRecord).all())

    employees = {e.id: e for e in db.query(Employee).all()}
    labor_cost = 0.0
    for att in db.query(AttendanceRecord).all():
        emp = employees.get(att.employee_id)
        if emp:
            labor_cost += (att.hours_worked + att.overtime_hours * 1.5) * emp.hourly_rate

    scrap_loss = 0.0
    prod_q = db.query(ProductionOrder).options(joinedload(ProductionOrder.product))
    if factory_id:
        prod_q = prod_q.filter(ProductionOrder.factory_id == factory_id)
    for po in prod_q.all():
        if po.product:
            scrap_loss += po.scrap_quantity * po.product.unit_cost

    ledger_by_cat: Dict[str, float] = {}
    for e in entries:
        ledger_by_cat[e.category] = ledger_by_cat.get(e.category, 0.0) + e.amount_usd

    total_ledger_cost = sum(ledger_by_cat.values())
    total_operating_cost = po_spend + maint_spend + labor_cost + scrap_loss + total_ledger_cost
    gross_profit = recognized_revenue - total_operating_cost
    gross_margin_pct = round((gross_profit / recognized_revenue) * 100.0, 2) if recognized_revenue > 0 else 0.0

    # Budget variance by budget row
    variance_rows: List[Dict[str, Any]] = []
    cc_map = {c.id: c for c in cost_centers}
    for b in budgets:
        actual = sum(
            e.amount_usd
            for e in entries
            if e.cost_center_id == b.cost_center_id and e.category == b.category
        )
        variance = round(b.allocated_usd - actual, 2)
        variance_rows.append(
            {
                "budget_id": b.id,
                "fiscal_period": b.fiscal_period,
                "cost_center": cc_map[b.cost_center_id].name if b.cost_center_id in cc_map else f"#{b.cost_center_id}",
                "category": b.category,
                "allocated_usd": round(b.allocated_usd, 2),
                "actual_usd": round(actual, 2),
                "variance_usd": variance,
                "status": "on_track" if variance >= 0 else "over_budget",
            }
        )

    return {
        "recognized_revenue_usd": round(recognized_revenue, 2),
        "procurement_spend_usd": round(po_spend, 2),
        "labor_cost_usd": round(labor_cost, 2),
        "maintenance_spend_usd": round(maint_spend, 2),
        "scrap_loss_usd": round(scrap_loss, 2),
        "ledger_cost_usd": round(total_ledger_cost, 2),
        "total_operating_cost_usd": round(total_operating_cost, 2),
        "gross_profit_usd": round(gross_profit, 2),
        "gross_margin_pct": gross_margin_pct,
        "cost_by_category": {k: round(v, 2) for k, v in ledger_by_cat.items()},
        "budget_variance": variance_rows,
    }


def compute_order_profitability(db: Session, factory_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Estimate unit & order profitability across production orders."""
    q = db.query(ProductionOrder).options(joinedload(ProductionOrder.product))
    if factory_id:
        q = q.filter(ProductionOrder.factory_id == factory_id)
    orders = q.order_by(ProductionOrder.created_at.desc()).all()

    entries = db.query(ManufacturingCostEntry).filter(ManufacturingCostEntry.production_order_id.isnot(None)).all()
    extra_by_order: Dict[int, float] = {}
    for e in entries:
        extra_by_order[e.production_order_id] = extra_by_order.get(e.production_order_id, 0.0) + e.amount_usd

    items: List[Dict[str, Any]] = []
    for o in orders:
        if not o.product:
            continue
        units = o.completed_quantity if o.completed_quantity > 0 else o.target_quantity
        est_revenue = round(units * o.product.unit_price, 2)
        base_mfg_cost = round((units + o.scrap_quantity) * o.product.unit_cost, 2)
        direct_overhead = round(extra_by_order.get(o.id, 0.0), 2)
        total_cost = round(base_mfg_cost + direct_overhead, 2)
        profit = round(est_revenue - total_cost, 2)
        margin_pct = round((profit / est_revenue) * 100.0, 2) if est_revenue > 0 else 0.0
        items.append(
            {
                "order_id": o.id,
                "order_number": o.order_number,
                "product_name": o.product.name,
                "status": o.status,
                "units": units,
                "scrap_units": o.scrap_quantity,
                "estimated_revenue_usd": est_revenue,
                "total_cost_usd": total_cost,
                "estimated_profit_usd": profit,
                "margin_pct": margin_pct,
            }
        )
    return items
