# Deployment Guide — FactoryMind

## Docker Compose (PostgreSQL + FastAPI + Nginx React SPA)

1. Ensure Docker and Docker Compose are installed.
2. Review environment overrides in `.env` or `docker-compose.yml` (set a strong `SECRET_KEY` and PostgreSQL credentials).
3. Build and start the stack:

```bash
docker compose up --build -d
```

4. Access the services:
   - Frontend UI: `http://localhost:3000`
   - Backend API & Swagger Docs: `http://localhost:8000/docs`
   - Health Endpoint: `http://localhost:8000/health`

## Production Hardening Checklist

- Replace default `SECRET_KEY` with a 64+ character cryptographic random secret.
- Use PostgreSQL (`DATABASE_URL=postgresql+psycopg2://...`) instead of SQLite for concurrent multi-worker deployments.
- Restrict `CORS_ORIGINS` to your production domain(s).
- Rotate default seeded demo passwords immediately after initial login.
- Mount persistent Docker volumes for `pgdata`, `ml_artifacts`, and `backups`.
