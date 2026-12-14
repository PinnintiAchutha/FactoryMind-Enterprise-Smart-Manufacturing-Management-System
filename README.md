# FactoryMind — Enterprise Smart Manufacturing Management System

**FactoryMind** is a full-stack, enterprise-grade Smart Manufacturing Execution & Intelligence Platform built with **Python (FastAPI, SQLAlchemy 2.0, Pydantic, Alembic, Scikit-learn, ReportLab)** and **React (TypeScript, Vite, Tailwind CSS)**. It runs completely locally without any external paid API keys.

## Key Capabilities

- **Manufacturing Operations Dashboard**: Real-time OEE (Availability × Performance × Quality), factory capacity comparison, machine health & utilization, bottleneck analysis, and live WebSocket telemetry.
- **Production Planning & Scheduling**: Production orders, machine/shift scheduling, batch tracking, capacity planning, and CSV bulk export/import.
- **Machine & Predictive Maintenance**: Equipment registry, IoT sensor telemetry ingestion with automatic anomaly flagging, downtime logs, maintenance work orders, and ML-driven failure risk scoring.
- **Inventory & Warehouse Management**: Multi-warehouse raw materials, supplier management, inbound/outbound/consumption ledger (`StockMovement`), purchase orders with receiving workflow, low-stock alerts, and inventory valuation.
- **Quality Management System (QMS)**: Batch inspections, quality scoring, defect records, CAPA (Corrective & Preventive Actions) lifecycle, and end-to-end batch traceability.
- **Workforce & Customer Management**: Employee skills, shift allocations, attendance tracking, customer accounts, order prioritization, and on-time delivery analytics.
- **Local AI/ML Manufacturing Intelligence**: Six locally trained Scikit-learn pipelines persisted with `joblib` and tracked in `ml_model_records`:
  1. Machine Failure Predictor (`RandomForestClassifier`)
  2. Production Demand Forecaster (`GradientBoostingRegressor`)
  3. Inventory Requirement Forecaster (`RandomForestRegressor`)
  4. Product Defect Classifier (`RandomForestClassifier` multi-class)
  5. Production OEE Efficiency Predictor (`GradientBoostingRegressor`)
  6. Sensor Anomaly Detector (`IsolationForest`)
- **Reports, Alerts & Enterprise Governance**: Previewable CSV & PDF (`reportlab`) reports, automated operational alert scanner, user preferences, 7-role RBAC permissions, immutable audit trail, system configurations, and JSON database backup/restore.

## Quick Start (Local Development)

### 1. Backend Setup

```powershell
cd backend
pip install -r requirements.txt
python -m alembic upgrade head
python -m app.seed
python -m uvicorn app.main:app --reload --port 8000
```

API docs available at `http://localhost:8000/docs` and `http://localhost:8000/redoc`.

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### 3. Demo Credentials

All seeded demo accounts use password `FactoryMind@2026`:

| Role | Username | Access Scope |
| :--- | :--- | :--- |
| Super Administrator | `admin` | Full multi-factory, RBAC, config, backup & ML access |
| Factory Administrator | `factory_admin` | Plant-wide operations & admin read access |
| Production Manager | `prod_mgr` | Production orders, schedules, machines, workforce, customers |
| Inventory Manager | `inv_mgr` | Warehouses, stock movements, purchase orders, customers |
| Quality Manager | `qc_mgr` | Inspections, defects, CAPA, batch traceability |
| Maintenance Engineer | `maint_eng` | Equipment, telemetry, maintenance & ML retraining |
| Floor Operator | `operator` | Read-only operational visibility |

## Documentation Index

- [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md)
- [DATABASE_DESIGN.md](DATABASE_DESIGN.md)
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md)
- [AI_ML_DOCUMENTATION.md](AI_ML_DOCUMENTATION.md)
- [DEVELOPMENT_GUIDE.md](DEVELOPMENT_GUIDE.md)
- [TESTING_GUIDE.md](TESTING_GUIDE.md)
- [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)
- [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md)
- [CHANGELOG.md](CHANGELOG.md)
