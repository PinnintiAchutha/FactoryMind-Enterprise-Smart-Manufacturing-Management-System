# Testing Guide — FactoryMind

## Backend Test Suite (Pytest)

The backend suite uses an isolated temporary SQLite database and temporary ML/backup directories (`backend/tests/conftest.py`) so tests never mutate development data.

```powershell
cd backend
python -m pytest --cov=app --cov-report=term-missing
```

### Covered Test Modules
- `tests/test_auth_rbac.py`: Login, registration, JWT refresh, RBAC permission boundaries across roles, admin user/config management.
- `tests/test_organizations_workforce.py`: Multi-factory & department CRUD, employees, shift schedules, attendance, workforce analytics.
- `tests/test_production_machines.py`: Production orders, scheduling, batch completion auto-updating orders, capacity plan, CSV export, machine registration, sensor anomaly flagging, downtime & maintenance closure.
- `tests/test_inventory_quality.py`: Stock movements, insufficient stock validation, purchase order receipt workflow, valuation, QMS inspections, batch quarantine, defects, CAPA closure, batch traceability.
- `tests/test_customers_reports_admin.py`: Customer orders, delivery tracking, all 6 JSON/CSV/PDF reports, notifications & preferences, database backup & restore.
- `tests/test_ml_pipelines.py`: Held-out validation metrics and inference APIs for all 6 Scikit-learn pipelines + retraining.
- `tests/test_websockets_e2e.py`: Health check, dashboard KPIs, bottlenecks, WebSocket telemetry handshake & ping/pong.
- `tests/test_enterprise_workflows.py`: Password change & token validation, production CSV bulk import & order lifecycle, machine telemetry/downtime/utilization analytics, inventory master data & low-stock filtering, quality validation & summaries, date-filtered reports, and admin backup/activity edge cases.

## Frontend Test Suite (Vitest + Testing Library)

```powershell
cd frontend
npm test
```

Production TypeScript + Vite bundle verification:

```powershell
cd frontend
npm run build
```
