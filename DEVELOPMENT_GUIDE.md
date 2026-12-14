# Development Guide — FactoryMind

## Prerequisites

- Python 3.12+
- Node.js 20+ and npm 10+
- Optional: PostgreSQL 16+ & Docker Desktop for containerized runs

## Local Environment Configuration

Copy `.env.example` to `.env` in `backend/` (optional — defaults work zero-config with local SQLite `factorymind.db`):

```env
APP_NAME=FactoryMind
APP_ENV=development
DATABASE_URL=sqlite:///./factorymind.db
SECRET_KEY=replace-in-production
```

## Database Migrations

```powershell
cd backend
python -m alembic upgrade head
```

When modifying models in `backend/app/models/`, generate a new migration:

```powershell
python -m alembic revision --autogenerate -m "describe_change"
python -m alembic upgrade head
```

## Seeding & Retraining ML Models

The FastAPI `lifespan` hook automatically creates tables and seeds initial data if empty. To run explicitly:

```powershell
cd backend
python -m app.seed
```

## Running Backend & Frontend in Development

Terminal 1 (Backend):

```powershell
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2 (Frontend with Vite proxy to `:8000`):

```powershell
cd frontend
npm run dev
```

## Troubleshooting

- **SQLite Foreign Key Issues**: `backend/app/core/database.py` automatically runs `PRAGMA foreign_keys=ON` on SQLite connections.
- **Port Conflicts**: Ensure ports `8000` (API) and `5173` (Vite) are free, or update `frontend/vite.config.ts`.
- **Missing ML Artifacts**: If `ml_artifacts/*.joblib` files are deleted, calling `/api/v1/ml/models` or `/api/v1/ml/train` automatically regenerates local datasets and retrains all 6 models.
