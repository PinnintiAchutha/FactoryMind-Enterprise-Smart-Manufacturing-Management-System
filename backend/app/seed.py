"""Idempotent enterprise database seed script for FactoryMind."""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.ml.registry import train_all_models
from app.models.auth import Permission, Role, SystemConfig, User
from app.models.customers import Customer, CustomerOrder, CustomerOrderItem
from app.models.finance import CostCenter, ManufacturingCostEntry, ProductionBudget
from app.models.inventory import (
    InventoryItem,
    PurchaseOrder,
    PurchaseOrderItem,
    RawMaterial,
    StockMovement,
    Supplier,
    Warehouse,
)
from app.models.machines import DowntimeRecord, Machine, MachineSensorReading, MaintenanceRecord
from app.models.mrp import BOMItem, BillOfMaterials
from app.models.organization import AttendanceRecord, Department, Employee, Factory, ShiftSchedule
from app.models.production import Product, ProductionBatch, ProductionOrder, ProductionSchedule
from app.models.quality import CorrectiveAction, DefectRecord, QualityInspection
from app.services.alert_service import evaluate_operational_alerts
from app.services.mrp_service import execute_mrp_explosion

PERMISSIONS_SPEC = [
    ("organizations:write", "organizations", "Create and modify factories and departments"),
    ("production:write", "production", "Manage products, production orders, schedules, and batches"),
    ("machines:write", "machines", "Manage machines, telemetry, and downtime records"),
    ("maintenance:write", "maintenance", "Create and update maintenance work orders"),
    ("inventory:write", "inventory", "Manage warehouses, suppliers, stock movements, and purchase orders"),
    ("quality:write", "quality", "Record inspections, defects, and CAPA actions"),
    ("workforce:write", "workforce", "Manage employees, shift schedules, and attendance"),
    ("customers:write", "customers", "Manage customers and sales orders"),
    ("ml:train", "ml", "Retrain local machine learning pipelines"),
    ("admin:read", "admin", "View users, roles, audit logs, and system configs"),
    ("admin:write", "admin", "Manage users, roles, configs, and backups"),
]

ROLE_PERMISSIONS_MAP = {
    "super_admin": [p[0] for p in PERMISSIONS_SPEC],
    "factory_admin": [
        "organizations:write",
        "production:write",
        "machines:write",
        "maintenance:write",
        "inventory:write",
        "quality:write",
        "workforce:write",
        "customers:write",
        "ml:train",
        "admin:read",
    ],
    "production_manager": ["production:write", "machines:write", "workforce:write", "customers:write"],
    "inventory_manager": ["inventory:write", "customers:write"],
    "quality_manager": ["quality:write", "production:write"],
    "maintenance_engineer": ["machines:write", "maintenance:write", "ml:train"],
    "employee": [],
}

ROLE_DISPLAY = {
    "super_admin": ("Super Administrator", "Full platform governance, security, and multi-factory administration"),
    "factory_admin": ("Factory Administrator", "Full plant operations and local configuration access"),
    "production_manager": ("Production Manager", "Production planning, scheduling, batches, and shift allocation"),
    "inventory_manager": ("Inventory Manager", "Warehouses, raw materials, suppliers, and procurement"),
    "quality_manager": ("Quality Manager", "Inspections, defect classification, and CAPA governance"),
    "maintenance_engineer": ("Maintenance Engineer", "Equipment telemetry, predictive care, and repairs"),
    "employee": ("Floor Operator", "Read-only operational dashboard and schedule visibility"),
}


def seed_database(db: Session, train_ml: bool = True) -> None:
    """Populate realistic multi-factory enterprise manufacturing data if not already seeded."""
    if db.query(Role).count() > 0 and db.query(User).count() > 0:
        if train_ml:
            from app.models.intelligence import MLModelRecord

            if db.query(MLModelRecord).count() == 0:
                train_all_models(db)
        return

    now = datetime.now(timezone.utc)
    today = date.today()

    # 1. Permissions & Roles
    perm_objs = {}
    for code, module, desc in PERMISSIONS_SPEC:
        p = db.query(Permission).filter(Permission.code == code).first()
        if not p:
            p = Permission(code=code, module=module, description=desc)
            db.add(p)
            db.flush()
        perm_objs[code] = p

    role_objs = {}
    for rname, perm_codes in ROLE_PERMISSIONS_MAP.items():
        disp, desc = ROLE_DISPLAY[rname]
        role = Role(name=rname, display_name=disp, description=desc, is_system=True)
        role.permissions = [perm_objs[c] for c in perm_codes]
        db.add(role)
        db.flush()
        role_objs[rname] = role

    # 2. Factories & Departments
    f1 = Factory(
        code="FAC-PUN-01",
        name="Pune Precision Plant",
        location="Chakan MIDC Phase II, Pune",
        country="India",
        timezone="Asia/Kolkata",
        daily_capacity_units=6500,
    )
    f2 = Factory(
        code="FAC-DET-02",
        name="Detroit Automated Assembly",
        location="Auburn Hills Industrial Park, MI",
        country="USA",
        timezone="America/Detroit",
        daily_capacity_units=5200,
    )
    db.add_all([f1, f2])
    db.flush()

    departments_spec = [
        (f1.id, "CNC", "CNC Machining", "Arjun Kulkarni", 91.0),
        (f1.id, "ASM", "Powertrain Assembly", "Meera Nair", 89.5),
        (f1.id, "QAL", "Metrology & Quality Lab", "Rohan Deshmukh", 96.0),
        (f2.id, "ROB", "Robotic Welding", "Elena Vance", 92.0),
        (f2.id, "PKG", "Automated Packaging", "Marcus Cole", 90.0),
        (f2.id, "MNT", "Reliability & Maintenance", "Vikram Singh", 94.0),
    ]
    depts = []
    for fid, code, name, head, eff in departments_spec:
        d = Department(factory_id=fid, code=code, name=name, head_name=head, target_efficiency_pct=eff)
        db.add(d)
        depts.append(d)
    db.flush()

    # 3. Users (password for all demo accounts: FactoryMind@2026)
    default_pw = hash_password("FactoryMind@2026")
    users_spec = [
        ("admin", "admin@factorymind.io", "Aarav Mehta", "super_admin", None),
        ("factory_admin", "plant.admin@factorymind.io", "Priya Sharma", "factory_admin", f1.id),
        ("prod_mgr", "production@factorymind.io", "Karan Verma", "production_manager", f1.id),
        ("inv_mgr", "inventory@factorymind.io", "Neha Joshi", "inventory_manager", f1.id),
        ("qc_mgr", "quality@factorymind.io", "Rohan Deshmukh", "quality_manager", f1.id),
        ("maint_eng", "maintenance@factorymind.io", "Vikram Singh", "maintenance_engineer", f2.id),
        ("operator", "operator@factorymind.io", "Suresh Patil", "employee", f1.id),
    ]
    for uname, email, fname, rname, fid in users_spec:
        db.add(
            User(
                username=uname,
                email=email,
                full_name=fname,
                hashed_password=default_pw,
                role_id=role_objs[rname].id,
                factory_id=fid,
                is_active=True,
            )
        )
    db.flush()

    # 4. System Configs
    configs = [
        ("oee.target_pct", "85.0", "production", "Enterprise target OEE percentage"),
        ("quality.pass_threshold_pct", "95.0", "quality", "Minimum batch quality score for automatic pass"),
        ("maintenance.health_alert_threshold", "70.0", "maintenance", "Health score below which alert triggers"),
        ("inventory.auto_alert_enabled", "true", "inventory", "Automatically generate low-stock alerts"),
        ("ml.retrain_interval_days", "7", "intelligence", "Recommended cadence for local ML model retraining"),
    ]
    for k, v, cat, desc in configs:
        db.add(SystemConfig(key=k, value=v, category=cat, description=desc, is_editable=True))

    # 5. Employees, Shifts & Attendance
    emp_data = [
        ("EMP-101", "Arjun Kulkarni", "arjun.k@factorymind.io", "Lead CNC Machinist", depts[0].id, ["CNC-5Axis", "CAD/CAM", "Metrology"], 34.0, 95.4),
        ("EMP-102", "Sneha Iyer", "sneha.i@factorymind.io", "Senior Assembly Tech", depts[1].id, ["Torque-Calibration", "PLC-Ops"], 29.5, 93.1),
        ("EMP-103", "Rohan Deshmukh", "rohan.d@factorymind.io", "Quality Assurance Lead", depts[2].id, ["ISO-9001", "CMM", "Six-Sigma"], 36.0, 96.8),
        ("EMP-104", "Vikram Singh", "vikram.s@factorymind.io", "Reliability Engineer", depts[5].id, ["Predictive-Maint", "Hydraulics", "SCADA"], 38.0, 94.5),
        ("EMP-105", "Elena Vance", "elena.v@factorymind.io", "Robotics Specialist", depts[3].id, ["KUKA-Weld", "Vision-QA"], 40.0, 97.2),
        ("EMP-106", "Marcus Cole", "marcus.c@factorymind.io", "Packaging Line Supervisor", depts[4].id, ["Lean-Ops", "WMS"], 31.0, 90.8),
        ("EMP-107", "Suresh Patil", "suresh.p@factorymind.io", "Machine Operator", depts[0].id, ["CNC-Lathe", "Safety-L2"], 24.0, 88.9),
        ("EMP-108", "Divya Nair", "divya.n@factorymind.io", "QC Inspector", depts[2].id, ["NDT", "SPC"], 28.0, 92.6),
    ]
    emps = []
    for code, name, email, title, did, skills, rate, prod in emp_data:
        e = Employee(
            employee_code=code,
            full_name=name,
            email=email,
            phone="+91-98200-11223",
            job_title=title,
            department_id=did,
            skills=skills,
            hourly_rate=rate,
            hire_date=today - timedelta(days=480),
            status="active",
            productivity_score=prod,
        )
        db.add(e)
        emps.append(e)
    db.flush()

    for idx, emp in enumerate(emps):
        shift_name = ("morning", "afternoon", "night")[idx % 3]
        db.add(
            ShiftSchedule(
                employee_id=emp.id,
                shift_date=today,
                shift_name=shift_name,
                start_time="06:00" if shift_name == "morning" else ("14:00" if shift_name == "afternoon" else "22:00"),
                end_time="14:00" if shift_name == "morning" else ("22:00" if shift_name == "afternoon" else "06:00"),
                assigned_line=f"Line-{chr(65 + (idx % 3))}",
            )
        )
        db.add(
            AttendanceRecord(
                employee_id=emp.id,
                work_date=today - timedelta(days=1),
                status="present",
                hours_worked=8.0,
                overtime_hours=1.5 if idx % 2 == 0 else 0.0,
                units_produced=140 + idx * 12,
            )
        )

    # 6. Machines, Telemetry, Maintenance & Downtime
    machines_spec = [
        ("MC-CNC-01", "5-Axis CNC Mill Alpha", "CNC Milling", "DMG MORI", "DMU-50", "SN-DMG-9001", f1.id, depts[0].id, "running", 2420.0, 89.5, 93.2, "low", 140),
        ("MC-CNC-02", "Precision Lathe Beta", "CNC Lathe", "Mazak", "QT-250", "SN-MZK-9002", f1.id, depts[0].id, "running", 4180.0, 91.2, 68.5, "high", 130),
        ("MC-ASM-01", "Automated Torque Cell", "Assembly Cell", "Bosch Rexroth", "TX-400", "SN-BRX-9003", f1.id, depts[1].id, "running", 1950.0, 84.0, 95.0, "low", 180),
        ("MC-ROB-01", "KUKA Arc Welder W1", "Robotic Welder", "KUKA", "KR-210", "SN-KUK-9004", f2.id, depts[3].id, "maintenance", 5210.0, 72.4, 54.0, "critical", 110),
        ("MC-ROB-02", "Laser Seam Welder W2", "Laser Welder", "Trumpf", "TruLaser-5", "SN-TRM-9005", f2.id, depts[3].id, "running", 1620.0, 87.8, 91.5, "low", 150),
        ("MC-PKG-01", "High-Speed Case Packer", "Packaging", "Sidel", "Cermex-WB", "SN-SDL-9006", f2.id, depts[4].id, "idle", 1290.0, 65.0, 89.0, "low", 220),
    ]
    machines = []
    for mc, name, mtype, mfr, mod, sn, fid, did, st, hrs, util, health, risk, cap in machines_spec:
        m = Machine(
            machine_code=mc,
            name=name,
            machine_type=mtype,
            manufacturer=mfr,
            model_number=mod,
            serial_number=sn,
            factory_id=fid,
            department_id=did,
            status=st,
            operating_hours=hrs,
            utilization_pct=util,
            health_score=health,
            failure_risk_level=risk,
            rated_capacity_per_hour=cap,
            last_maintenance_at=now - timedelta(days=28),
            next_maintenance_due=now + timedelta(days=14),
        )
        db.add(m)
        machines.append(m)
    db.flush()

    for idx, m in enumerate(machines):
        for step in range(4):
            is_high = m.failure_risk_level in ("high", "critical")
            db.add(
                MachineSensorReading(
                    machine_id=m.id,
                    temperature_c=89.5 + step * 1.4 if is_high else 69.0 + step * 0.8,
                    vibration_mm_s=6.4 + step * 0.3 if is_high else 2.2 + step * 0.15,
                    pressure_bar=7.9 if is_high else 6.3,
                    rpm=1420.0 + idx * 35,
                    power_kw=25.4 if is_high else 17.8,
                    anomaly_flag=is_high and step >= 2,
                    recorded_at=now - timedelta(hours=(4 - step) * 2),
                )
            )

    db.add_all(
        [
            MaintenanceRecord(
                machine_id=machines[3].id,
                maintenance_type="predictive",
                priority="critical",
                status="in_progress",
                title="Spindle bearing & servo thermal overhaul",
                description="Triggered by elevated vibration > 6.5 mm/s and thermal drift.",
                assigned_to="Vikram Singh",
                scheduled_date=now,
                cost=1850.0,
                downtime_hours=4.5,
            ),
            MaintenanceRecord(
                machine_id=machines[1].id,
                maintenance_type="preventive",
                priority="high",
                status="scheduled",
                title="Chuck lubrication & coolant flush",
                description="Preventive 4,000-hour inspection cycle.",
                assigned_to="Vikram Singh",
                scheduled_date=now + timedelta(days=2),
                cost=620.0,
            ),
            MaintenanceRecord(
                machine_id=machines[0].id,
                maintenance_type="preventive",
                priority="low",
                status="completed",
                title="Quarterly laser calibration",
                description="Verified 0.005mm repeatability.",
                assigned_to="Arjun Kulkarni",
                scheduled_date=now - timedelta(days=20),
                completed_at=now - timedelta(days=20),
                cost=420.0,
                downtime_hours=1.5,
            ),
        ]
    )

    db.add_all(
        [
            DowntimeRecord(
                machine_id=machines[3].id,
                category="mechanical",
                reason="Servo overheating shutdown",
                started_at=now - timedelta(hours=6),
                ended_at=now - timedelta(hours=4),
                duration_minutes=120.0,
                production_loss_units=220,
            ),
            DowntimeRecord(
                machine_id=machines[1].id,
                category="changeover",
                reason="Fixture tooling changeover for EV Housing batch",
                started_at=now - timedelta(days=1, hours=3),
                ended_at=now - timedelta(days=1, hours=2, minutes=15),
                duration_minutes=45.0,
                production_loss_units=85,
            ),
        ]
    )

    # 7. Products, Production Orders, Schedules & Batches
    products_spec = [
        ("PRD-EVH-100", "EV Motor Housing", "Powertrain", "units", 3.2, 245.0, 138.0, 420, 150),
        ("PRD-GBX-200", "Helical Gearbox Shaft", "Transmission", "units", 2.4, 165.0, 88.0, 680, 200),
        ("PRD-BRK-300", "Ventilated Brake Rotor", "Chassis", "units", 1.8, 95.0, 49.0, 1150, 300),
        ("PRD-HYD-400", "Hydraulic Valve Manifold", "Hydraulics", "units", 4.1, 310.0, 175.0, 210, 100),
    ]
    products = []
    for sku, name, cat, unit, cyc, price, cost, stk, reord in products_spec:
        p = Product(
            sku=sku,
            name=name,
            category=cat,
            unit=unit,
            standard_cycle_time_min=cyc,
            unit_price=price,
            unit_cost=cost,
            stock_quantity=stk,
            reorder_level=reord,
        )
        db.add(p)
        products.append(p)
    db.flush()

    po1 = ProductionOrder(
        order_number="PO-2026-001",
        product_id=products[0].id,
        factory_id=f1.id,
        target_quantity=600,
        completed_quantity=420,
        scrap_quantity=8,
        priority="high",
        status="in_progress",
        planned_start=now - timedelta(days=2),
        due_date=now + timedelta(days=2),
        actual_start=now - timedelta(days=2),
        notes="Priority EV OEM shipment",
    )
    po2 = ProductionOrder(
        order_number="PO-2026-002",
        product_id=products[1].id,
        factory_id=f1.id,
        target_quantity=800,
        completed_quantity=800,
        scrap_quantity=11,
        priority="normal",
        status="completed",
        planned_start=now - timedelta(days=6),
        due_date=now - timedelta(days=1),
        actual_start=now - timedelta(days=6),
        actual_end=now - timedelta(days=1),
    )
    po3 = ProductionOrder(
        order_number="PO-2026-003",
        product_id=products[2].id,
        factory_id=f2.id,
        target_quantity=1000,
        completed_quantity=250,
        scrap_quantity=5,
        priority="urgent",
        status="in_progress",
        planned_start=now - timedelta(days=1),
        due_date=now + timedelta(days=3),
        actual_start=now - timedelta(days=1),
    )
    po4 = ProductionOrder(
        order_number="PO-2026-004",
        product_id=products[3].id,
        factory_id=f2.id,
        target_quantity=350,
        completed_quantity=0,
        scrap_quantity=0,
        priority="normal",
        status="scheduled",
        planned_start=now + timedelta(days=1),
        due_date=now + timedelta(days=6),
    )
    db.add_all([po1, po2, po3, po4])
    db.flush()

    db.add_all(
        [
            ProductionSchedule(
                production_order_id=po1.id,
                machine_id=machines[0].id,
                shift_name="morning",
                allocated_units=300,
                scheduled_start=now,
                scheduled_end=now + timedelta(hours=8),
                status="in_progress",
                utilization_impact_pct=26.8,
            ),
            ProductionSchedule(
                production_order_id=po3.id,
                machine_id=machines[4].id,
                shift_name="afternoon",
                allocated_units=450,
                scheduled_start=now + timedelta(hours=2),
                scheduled_end=now + timedelta(hours=10),
                status="scheduled",
                utilization_impact_pct=37.5,
            ),
        ]
    )

    b1 = ProductionBatch(
        batch_number="BAT-2612-A1",
        production_order_id=po1.id,
        quantity_produced=420,
        quantity_rejected=8,
        status="approved",
        manufactured_at=now - timedelta(hours=14),
        raw_material_lot="LOT-AL6061-88",
    )
    b2 = ProductionBatch(
        batch_number="BAT-2612-B2",
        production_order_id=po2.id,
        quantity_produced=800,
        quantity_rejected=11,
        status="approved",
        manufactured_at=now - timedelta(days=1),
        raw_material_lot="LOT-4140ST-42",
    )
    b3 = ProductionBatch(
        batch_number="BAT-2612-C3",
        production_order_id=po3.id,
        quantity_produced=250,
        quantity_rejected=18,
        status="quarantined",
        manufactured_at=now - timedelta(hours=5),
        raw_material_lot="LOT-CAST-19",
    )
    db.add_all([b1, b2, b3])
    db.flush()

    # 8. Warehouses, Suppliers, Raw Materials, Inventory, POs
    wh1 = Warehouse(code="WH-PUN-A", name="Pune Central Warehouse", factory_id=f1.id, location="Chakan Block A", capacity_sqm=4200.0)
    wh2 = Warehouse(code="WH-DET-B", name="Detroit Logistics Hub", factory_id=f2.id, location="Auburn Bay 3", capacity_sqm=3600.0)
    db.add_all([wh1, wh2])
    db.flush()

    sup1 = Supplier(code="SUP-ALCOA", name="Apex Alloys & Metals", contact_person="Rajesh Patel", email="sales@apexalloys.com", phone="+91-22-4090-1100", lead_time_days=5, reliability_score=96.5)
    sup2 = Supplier(code="SUP-BOSCH", name="EuroPrecision Components", contact_person="Hans Weber", email="orders@europrecision.de", phone="+49-711-8890", lead_time_days=10, reliability_score=92.0)
    db.add_all([sup1, sup2])
    db.flush()

    mats_spec = [
        ("MAT-AL6061", "Aluminum 6061-T6 Billet", "Metals", "kg", 6.4, 500.0, 200.0, sup1.id),
        ("MAT-ST4140", "4140 Chromoly Steel Bar", "Metals", "kg", 4.8, 600.0, 250.0, sup1.id),
        ("MAT-BRG-SKF", "Ceramic Ball Bearing 6205", "Components", "pcs", 18.5, 300.0, 120.0, sup2.id),
        ("MAT-SEAL-VIT", "Viton High-Temp Hydraulic Seal", "Polymers", "pcs", 4.2, 400.0, 150.0, sup2.id),
    ]
    mats = []
    for sku, name, cat, unit, cost, rop, safety, sid in mats_spec:
        rm = RawMaterial(sku=sku, name=name, category=cat, unit=unit, unit_cost=cost, reorder_point=rop, safety_stock=safety, supplier_id=sid)
        db.add(rm)
        mats.append(rm)
    db.flush()

    inv1 = InventoryItem(warehouse_id=wh1.id, raw_material_id=mats[0].id, quantity_on_hand=1450.0, reserved_quantity=200.0, bin_location="A-01")
    inv2 = InventoryItem(warehouse_id=wh1.id, raw_material_id=mats[1].id, quantity_on_hand=420.0, reserved_quantity=100.0, bin_location="A-04")  # Low stock!
    inv3 = InventoryItem(warehouse_id=wh2.id, raw_material_id=mats[2].id, quantity_on_hand=260.0, reserved_quantity=50.0, bin_location="B-12")  # Low stock!
    inv4 = InventoryItem(warehouse_id=wh2.id, raw_material_id=mats[3].id, quantity_on_hand=980.0, reserved_quantity=120.0, bin_location="B-15")
    db.add_all([inv1, inv2, inv3, inv4])
    db.flush()

    db.add_all(
        [
            StockMovement(inventory_item_id=inv1.id, movement_type="inbound", quantity=1600.0, reference_number="GRN-1001", performed_by="inv_mgr"),
            StockMovement(inventory_item_id=inv1.id, movement_type="consumption", quantity=150.0, reference_number="PO-2026-001", performed_by="prod_mgr"),
            StockMovement(inventory_item_id=inv2.id, movement_type="consumption", quantity=280.0, reference_number="PO-2026-002", performed_by="prod_mgr"),
        ]
    )

    po_pur = PurchaseOrder(
        po_number="PUR-2612-001",
        supplier_id=sup1.id,
        warehouse_id=wh1.id,
        status="ordered",
        total_amount=4800.0,
        expected_delivery=now + timedelta(days=3),
        notes="Replenishment for 4140 Steel",
    )
    db.add(po_pur)
    db.flush()
    db.add(PurchaseOrderItem(purchase_order_id=po_pur.id, raw_material_id=mats[1].id, quantity=1000.0, unit_cost=4.8))

    # 8b. Bills of Materials & initial MRP Run
    bom1 = BillOfMaterials(product_id=products[0].id, version="v1.0", is_active=True, yield_pct=98.0, notes="Precision spindle primary BOM")
    bom2 = BillOfMaterials(product_id=products[1].id, version="v1.0", is_active=True, yield_pct=97.5, notes="Servo actuator sub-assembly BOM")
    db.add_all([bom1, bom2])
    db.flush()
    db.add_all(
        [
            BOMItem(bom_id=bom1.id, raw_material_id=mats[0].id, quantity_per_unit=2.5, scrap_allowance_pct=3.0, unit="kg"),
            BOMItem(bom_id=bom1.id, raw_material_id=mats[2].id, quantity_per_unit=2.0, scrap_allowance_pct=1.0, unit="pcs"),
            BOMItem(bom_id=bom2.id, raw_material_id=mats[1].id, quantity_per_unit=3.2, scrap_allowance_pct=2.5, unit="kg"),
            BOMItem(bom_id=bom2.id, raw_material_id=mats[3].id, quantity_per_unit=4.0, scrap_allowance_pct=2.0, unit="pcs"),
        ]
    )
    db.flush()
    execute_mrp_explosion(db, horizon_days=21, created_by="system")

    # 9. Quality Inspections, Defects & CAPA
    qi1 = QualityInspection(
        inspection_code="QC-2612-001",
        batch_id=b1.id,
        inspector_name="Rohan Deshmukh",
        sample_size=100,
        passed_count=98,
        rejected_count=2,
        quality_score=98.0,
        result="passed",
        inspected_at=now - timedelta(hours=12),
    )
    qi2 = QualityInspection(
        inspection_code="QC-2612-002",
        batch_id=b3.id,
        inspector_name="Divya Nair",
        sample_size=50,
        passed_count=41,
        rejected_count=9,
        quality_score=82.0,
        result="failed",
        inspected_at=now - timedelta(hours=3),
        notes="Dimensional runout out of tolerance on brake rotor flange.",
    )
    db.add_all([qi1, qi2])
    db.flush()

    def1 = DefectRecord(
        inspection_id=qi2.id,
        defect_type="dimensional",
        severity="major",
        quantity=9,
        root_cause="Worn spindle collet causing 0.08mm radial runout",
        disposition="rework",
    )
    db.add(def1)
    db.flush()

    db.add(
        CorrectiveAction(
            defect_id=def1.id,
            action_title="Replace spindle collet & recalibrate CMM fixture",
            owner_name="Rohan Deshmukh",
            status="in_progress",
            due_date=now + timedelta(days=2),
        )
    )

    # 10. Customers & Customer Orders
    c1 = Customer(customer_code="CUST-VOLT", name="VoltDrive EV Motors", industry="Electric Vehicles", contact_name="Sarah Jenkins", email="procurement@voltdrive.com", phone="+1-313-555-0188", address="Detroit, MI", tier="strategic")
    c2 = Customer(customer_code="CUST-BHARAT", name="Bharat Heavy Mobility", industry="Commercial Vehicles", contact_name="Anand Rao", email="supply@bharatmobility.in", phone="+91-20-6670-9000", address="Pune, India", tier="enterprise")
    db.add_all([c1, c2])
    db.flush()

    co1 = CustomerOrder(
        order_number="CO-2612-101",
        customer_id=c1.id,
        priority="urgent",
        status="in_production",
        total_amount=98000.0,
        order_date=now - timedelta(days=3),
        delivery_due_date=now + timedelta(days=1),
        notes="Linked to PO-2026-001",
    )
    co2 = CustomerOrder(
        order_number="CO-2612-102",
        customer_id=c2.id,
        priority="normal",
        status="confirmed",
        total_amount=66000.0,
        order_date=now - timedelta(days=1),
        delivery_due_date=now + timedelta(days=7),
    )
    db.add_all([co1, co2])
    db.flush()
    db.add_all(
        [
            CustomerOrderItem(customer_order_id=co1.id, product_id=products[0].id, quantity=400, unit_price=245.0),
            CustomerOrderItem(customer_order_id=co2.id, product_id=products[1].id, quantity=400, unit_price=165.0),
        ]
    )

    # 10b. Cost Centers, Budgets & Manufacturing Cost Ledger
    cc1 = CostCenter(code="CC-PUN-CNC", name="Pune Precision Machining", factory_id=f1.id, monthly_budget_usd=65000.0, manager_name="Aarav Sharma")
    cc2 = CostCenter(code="CC-DET-ASM", name="Detroit Assembly Line", factory_id=f2.id, monthly_budget_usd=58000.0, manager_name="Marcus Vance")
    db.add_all([cc1, cc2])
    db.flush()

    period = now.strftime("%Y-%m")
    db.add_all(
        [
            ProductionBudget(fiscal_period=period, cost_center_id=cc1.id, category="energy", allocated_usd=12000.0, notes="CNC spindle & HVAC power budget"),
            ProductionBudget(fiscal_period=period, cost_center_id=cc1.id, category="overhead", allocated_usd=18000.0, notes="Tooling & calibration overhead"),
            ProductionBudget(fiscal_period=period, cost_center_id=cc2.id, category="energy", allocated_usd=10500.0, notes="Robotic welding cell power"),
            ManufacturingCostEntry(cost_center_id=cc1.id, production_order_id=po1.id, category="energy", amount_usd=7840.0, description="Monthly kWh draw for Line A CNC", reference_code="UTIL-2612-A", recorded_by="admin"),
            ManufacturingCostEntry(cost_center_id=cc1.id, production_order_id=po1.id, category="overhead", amount_usd=9250.0, description="Carbide inserts and coolant replenishment", reference_code="OVH-2612-01", recorded_by="admin"),
            ManufacturingCostEntry(cost_center_id=cc2.id, production_order_id=po3.id, category="energy", amount_usd=11200.0, description="Peak-hour robotic weld power surcharge", reference_code="UTIL-2612-B", recorded_by="admin"),
        ]
    )

    db.commit()

    # 11. Generate operational alerts & train all 6 Scikit-learn ML models
    evaluate_operational_alerts(db)
    if train_ml:
        train_all_models(db)


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    try:
        seed_database(session, train_ml=True)
        print("FactoryMind database seeded and ML models trained successfully.")
    finally:
        session.close()
