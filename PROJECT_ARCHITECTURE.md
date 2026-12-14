# Project Architecture — FactoryMind

## System Topology

FactoryMind follows a modular three-tier enterprise architecture:

```
┌──────────────────────────────────────────────────────────┐
│           React 18 + TypeScript + Tailwind SPA           │
│  AuthContext · ThemeContext · WebSocketContext · Router  │
└───────────────────────────┬──────────────────────────────┘
                            │ HTTP REST (/api/v1) & WS
┌───────────────────────────▼──────────────────────────────┐
│                 FastAPI Application Layer                │
│  JWT + RBAC Security · Structured JSON Logging · Errors  │
│  Routers: auth, admin, dashboard, organizations,         │
│  production, machines, maintenance, inventory, quality,  │
│  workforce, customers, ml, reports, notifications, ws    │
└──────────────┬───────────────────────────┬───────────────┘
               │                           │
┌──────────────▼───────────┐ ┌─────────────▼───────────────┐
│   SQLAlchemy 2.0 ORM     │ │  Local Scikit-learn Engine  │
│ PostgreSQL / SQLite DB   │ │  6 Pipelines + Joblib Store │
│ Alembic Migrations       │ │  CSV Synthetic Datasets     │
└──────────────────────────┘ └─────────────────────────────┘
```

## Backend Directory Structure

- `backend/app/core/` — `config.py` (Pydantic Settings), `database.py` (engine & session lifecycle), `security.py` (`bcrypt` + `PyJWT` + RBAC dependencies), `logging.py` (JSON formatter), `exceptions.py` (global error handlers), `websocket.py` (`ConnectionManager`).
- `backend/app/models/` — 32 normalized SQLAlchemy 2.0 ORM models grouped by bounded context (`auth`, `organization`, `machines`, `production`, `inventory`, `quality`, `customers`, `intelligence`).
- `backend/app/schemas/` — Strict Pydantic v2 request/response DTOs and paginated wrappers.
- `backend/app/services/` — Domain services (`audit_service`, `alert_service`, `analytics_service`, `report_service`, `backup_service`).
- `backend/app/ml/` — `data_generator.py`, `pipelines.py`, and `registry.py` managing local training, validation, persistence, and inference.
- `backend/app/api/v1/` — Versioned REST + WebSocket routers.

## Frontend Directory Structure

- `frontend/src/api/client.ts` — Typed fetch client with automatic JWT access token injection, refresh-token retry on `401`, and authenticated blob downloads.
- `frontend/src/context/` — `AuthContext`, `ThemeContext` (persisted light/dark mode), and `WebSocketContext` (real-time shop-floor event buffer).
- `frontend/src/components/` — `Layout.tsx` (responsive navigation shell) and `UI.tsx` (reusable `DataTable`, `KpiCard`, `HorizontalBarChart`, `Modal`, `StatusBadge`).
- `frontend/src/pages/` — 12 functional modules covering every manufacturing, quality, inventory, ML, reporting, alerting, and admin workflow.
