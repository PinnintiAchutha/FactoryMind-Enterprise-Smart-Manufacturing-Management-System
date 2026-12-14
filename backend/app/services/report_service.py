"""Report generation service producing structured datasets, CSV, and PDF exports."""

import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session, joinedload

from app.models.inventory import InventoryItem
from app.models.machines import Machine, MaintenanceRecord
from app.models.organization import Employee
from app.models.production import ProductionOrder
from app.models.quality import QualityInspection
from app.services.backup_service import rows_to_csv_bytes


def build_report_table(
    db: Session,
    report_type: str,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    factory_id: Optional[int] = None,
) -> Tuple[str, List[str], List[List[Any]]]:
    """Assemble title, headers, and rows for a requested manufacturing report type."""
    if report_type == "production":
        q = db.query(ProductionOrder).options(joinedload(ProductionOrder.product), joinedload(ProductionOrder.factory))
        if factory_id:
            q = q.filter(ProductionOrder.factory_id == factory_id)
        if start_date:
            q = q.filter(ProductionOrder.created_at >= start_date)
        if end_date:
            q = q.filter(ProductionOrder.created_at <= end_date)
        rows = [
            [
                o.order_number,
                o.product.name if o.product else f"#{o.product_id}",
                o.factory.name if o.factory else f"#{o.factory_id}",
                o.target_quantity,
                o.completed_quantity,
                o.scrap_quantity,
                o.priority,
                o.status,
                o.due_date.strftime("%Y-%m-%d"),
            ]
            for o in q.order_by(ProductionOrder.created_at.desc()).all()
        ]
        return (
            "Production Performance Report",
            ["Order #", "Product", "Factory", "Target", "Completed", "Scrap", "Priority", "Status", "Due Date"],
            rows,
        )

    if report_type == "machines":
        q = db.query(Machine)
        if factory_id:
            q = q.filter(Machine.factory_id == factory_id)
        rows = [
            [
                m.machine_code,
                m.name,
                m.machine_type,
                m.status,
                f"{m.utilization_pct:.1f}%",
                f"{m.health_score:.1f}%",
                m.failure_risk_level,
                f"{m.operating_hours:.0f}h",
            ]
            for m in q.order_by(Machine.machine_code.asc()).all()
        ]
        return (
            "Machine & Equipment Performance Report",
            ["Code", "Machine Name", "Type", "Status", "Utilization", "Health Score", "Failure Risk", "Op Hours"],
            rows,
        )

    if report_type == "inventory":
        items = db.query(InventoryItem).options(joinedload(InventoryItem.raw_material), joinedload(InventoryItem.warehouse)).all()
        rows = [
            [
                i.warehouse.name if i.warehouse else i.warehouse_id,
                i.raw_material.sku if i.raw_material else i.raw_material_id,
                i.raw_material.name if i.raw_material else "-",
                f"{i.quantity_on_hand:.1f}",
                i.raw_material.reorder_point if i.raw_material else 0,
                f"${(i.quantity_on_hand * (i.raw_material.unit_cost if i.raw_material else 0)):.2f}",
                "LOW" if (i.raw_material and i.quantity_on_hand <= i.raw_material.reorder_point) else "OK",
            ]
            for i in items
        ]
        return (
            "Inventory & Warehouse Valuation Report",
            ["Warehouse", "SKU", "Material", "On Hand", "Reorder Pt", "Valuation", "Stock Status"],
            rows,
        )

    if report_type == "quality":
        q = db.query(QualityInspection)
        if start_date:
            q = q.filter(QualityInspection.inspected_at >= start_date)
        if end_date:
            q = q.filter(QualityInspection.inspected_at <= end_date)
        rows = [
            [
                ins.inspection_code,
                ins.batch_id,
                ins.inspector_name,
                ins.sample_size,
                ins.passed_count,
                ins.rejected_count,
                f"{ins.quality_score:.1f}%",
                ins.result.upper(),
                ins.inspected_at.strftime("%Y-%m-%d"),
            ]
            for ins in q.order_by(QualityInspection.inspected_at.desc()).all()
        ]
        return (
            "Quality Control Inspection Report",
            ["Inspection #", "Batch ID", "Inspector", "Sample", "Passed", "Rejected", "Score", "Result", "Date"],
            rows,
        )

    if report_type == "workforce":
        employees = db.query(Employee).order_by(Employee.employee_code.asc()).all()
        rows = [
            [
                e.employee_code,
                e.full_name,
                e.job_title,
                e.department_id,
                ", ".join(e.skills or []),
                f"{e.productivity_score:.1f}%",
                e.status,
                e.hire_date.isoformat(),
            ]
            for e in employees
        ]
        return (
            "Workforce & Productivity Report",
            ["Emp Code", "Full Name", "Title", "Dept ID", "Skills", "Productivity", "Status", "Hire Date"],
            rows,
        )

    if report_type == "maintenance":
        q = db.query(MaintenanceRecord)
        if start_date:
            q = q.filter(MaintenanceRecord.scheduled_date >= start_date)
        if end_date:
            q = q.filter(MaintenanceRecord.scheduled_date <= end_date)
        rows = [
            [
                r.id,
                r.machine_id,
                r.maintenance_type,
                r.priority,
                r.status,
                r.title,
                r.assigned_to or "-",
                f"${r.cost:.2f}",
                r.scheduled_date.strftime("%Y-%m-%d"),
            ]
            for r in q.order_by(MaintenanceRecord.scheduled_date.desc()).all()
        ]
        return (
            "Equipment Maintenance Report",
            ["ID", "Machine ID", "Type", "Priority", "Status", "Title", "Assigned To", "Cost", "Scheduled"],
            rows,
        )

    raise ValueError(f"Unsupported report type '{report_type}'")


def generate_pdf_bytes(title: str, headers: List[str], rows: List[List[Any]]) -> bytes:
    """Render an enterprise tabular PDF document using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(letter), topMargin=32, bottomMargin=32, leftMargin=28, rightMargin=28)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>FactoryMind Enterprise — {title}</b>", styles["Title"]),
        Paragraph(f"Generated UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}", styles["Normal"]),
        Spacer(1, 14),
    ]

    table_data = [headers] + [[str(cell) for cell in row] for row in rows]
    if len(table_data) == 1:
        table_data.append(["No records found for selected filters"] + [""] * (len(headers) - 1))

    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(tbl)
    doc.build(elements)
    return buffer.getvalue()


def generate_csv_bytes(headers: List[str], rows: List[List[Any]]) -> bytes:
    return rows_to_csv_bytes(headers, rows)
