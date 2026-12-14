# Changelog — FactoryMind

## [1.0.0] - 2026-12-14

### Added
- Complete FastAPI backend with 15 API modules (`auth`, `admin`, `dashboard`, `organizations`, `production`, `machines`, `maintenance`, `inventory`, `quality`, `workforce`, `customers`, `ml`, `reports`, `notifications`, `ws`).
- Normalized 32-table SQLAlchemy 2.0 schema with Alembic migrations (`795c87e145ef_initial_schema.py`) supporting PostgreSQL and SQLite.
- Six locally trained Scikit-learn ML pipelines (`machine_failure`, `demand_forecast`, `inventory_requirement`, `defect_classification`, `efficiency_prediction`, `anomaly_detection`) with `joblib` persistence.
- React 18 + TypeScript + Tailwind CSS enterprise dashboard covering all manufacturing modules with light/dark themes and live WebSocket updates.
- Downloadable CSV and ReportLab PDF reports across 6 operational categories.
- Dockerfiles, Nginx SPA proxy config, `docker-compose.yml`, automated pytest + Vitest test suites, and complete project documentation.

### Fixed & Enhanced
- Fixed `restore_json_backup` in `backend/app/services/backup_service.py` to handle composite primary keys (such as `role_permissions`) without duplicate-key integrity errors.
- Added date-range filtering & summary charts to Reports, target-machine ML scoring & benchmark chart to AI/ML Hub, CSV bulk order import & product catalog to Production, sensor/downtime inspection & logging to Machines, stock ledger & raw material creation to Inventory, defect/CAPA creation to Quality, shift/attendance/skills workflows to Workforce, customer registration to Customers, and plant registration/config editing/user toggle to Admin.
- Expanded backend (`test_enterprise_workflows.py`) and frontend (`App.test.tsx`) test suites.
