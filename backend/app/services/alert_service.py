"""Automated operational alert evaluation and notification dispatch service."""

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.core.websocket import ws_manager
from app.models.customers import CustomerOrder
from app.models.intelligence import Notification
from app.models.inventory import InventoryItem
from app.models.machines import Machine
from app.models.production import ProductionOrder


def emit_notification(
    db: Session,
    *,
    category: str,
    severity: str,
    title: str,
    message: str,
    entity_type: Optional[str] = None,
    entity_id: Optional[str] = None,
    user_id: Optional[int] = None,
) -> Notification:
    """Create a notification record and broadcast over WebSocket."""
    notif = Notification(
        user_id=user_id,
        category=category,
        severity=severity,
        title=title,
        message=message,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        is_read=False,
    )
    db.add(notif)
    db.flush()
    ws_manager.broadcast_sync(
        "notification",
        {
            "id": notif.id,
            "category": category,
            "severity": severity,
            "title": title,
            "message": message,
        },
    )
    return notif


def evaluate_operational_alerts(db: Session) -> List[Notification]:
    """Scan live operational tables and generate non-duplicate alerts for active issues."""
    created: List[Notification] = []
    now = datetime.now(timezone.utc)

    # 1. Low-stock raw materials
    inv_items = db.query(InventoryItem).all()
    for item in inv_items:
        mat = item.raw_material
        if mat and item.quantity_on_hand <= mat.reorder_point:
            existing = (
                db.query(Notification)
                .filter(
                    Notification.category == "low_inventory",
                    Notification.entity_type == "inventory_item",
                    Notification.entity_id == str(item.id),
                    Notification.is_read.is_(False),
                )
                .first()
            )
            if not existing:
                created.append(
                    emit_notification(
                        db,
                        category="low_inventory",
                        severity="critical" if item.quantity_on_hand <= mat.safety_stock else "warning",
                        title=f"Low Stock: {mat.name}",
                        message=(
                            f"{mat.name} ({mat.sku}) in {item.warehouse.name} is at "
                            f"{item.quantity_on_hand:.1f} {mat.unit} (reorder point: {mat.reorder_point:.1f})."
                        ),
                        entity_type="inventory_item",
                        entity_id=str(item.id),
                    )
                )

    # 2. High-risk or down machines
    machines = db.query(Machine).all()
    for m in machines:
        if m.status == "down" or m.failure_risk_level in ("high", "critical"):
            existing = (
                db.query(Notification)
                .filter(
                    Notification.category == "maintenance",
                    Notification.entity_type == "machine",
                    Notification.entity_id == str(m.id),
                    Notification.is_read.is_(False),
                )
                .first()
            )
            if not existing:
                created.append(
                    emit_notification(
                        db,
                        category="maintenance",
                        severity="critical" if m.status == "down" or m.failure_risk_level == "critical" else "warning",
                        title=f"Machine Alert: {m.machine_code}",
                        message=f"{m.name} status is '{m.status}' with '{m.failure_risk_level}' failure risk (Health: {m.health_score:.1f}%).",
                        entity_type="machine",
                        entity_id=str(m.id),
                    )
                )

    # 3. Overdue or at-risk production orders
    orders = db.query(ProductionOrder).filter(ProductionOrder.status.in_(["planned", "scheduled", "in_progress"])).all()
    for po in orders:
        due = po.due_date if po.due_date.tzinfo else po.due_date.replace(tzinfo=timezone.utc)
        if due < now:
            existing = (
                db.query(Notification)
                .filter(
                    Notification.category == "production_delay",
                    Notification.entity_type == "production_order",
                    Notification.entity_id == str(po.id),
                    Notification.is_read.is_(False),
                )
                .first()
            )
            if not existing:
                created.append(
                    emit_notification(
                        db,
                        category="production_delay",
                        severity="warning",
                        title=f"Delayed Order: {po.order_number}",
                        message=f"Production order {po.order_number} passed its due date ({due.date().isoformat()}).",
                        entity_type="production_order",
                        entity_id=str(po.id),
                    )
                )

    # 4. Customer orders due within 48h
    cust_orders = db.query(CustomerOrder).filter(CustomerOrder.status.in_(["pending", "confirmed", "in_production"])).all()
    for co in cust_orders:
        due = co.delivery_due_date if co.delivery_due_date.tzinfo else co.delivery_due_date.replace(tzinfo=timezone.utc)
        if due <= now + timedelta(days=2):
            existing = (
                db.query(Notification)
                .filter(
                    Notification.category == "order_deadline",
                    Notification.entity_type == "customer_order",
                    Notification.entity_id == str(co.id),
                    Notification.is_read.is_(False),
                )
                .first()
            )
            if not existing:
                created.append(
                    emit_notification(
                        db,
                        category="order_deadline",
                        severity="warning",
                        title=f"Upcoming Delivery Deadline: {co.order_number}",
                        message=f"Customer order {co.order_number} is due by {due.date().isoformat()}.",
                        entity_type="customer_order",
                        entity_id=str(co.id),
                    )
                )

    db.commit()
    return created
