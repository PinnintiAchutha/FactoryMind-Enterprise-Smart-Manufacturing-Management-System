"""Pytest fixtures providing an isolated SQLite database and FastAPI TestClient."""

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Configure isolated temp directories before importing app modules
_TEST_TMP = Path(tempfile.mkdtemp(prefix="factorymind_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_TMP / 'test_factorymind.db'}"
os.environ["ML_MODELS_DIR"] = str(_TEST_TMP / "ml_artifacts")
os.environ["DATA_DIR"] = str(_TEST_TMP / "data")
os.environ["BACKUP_DIR"] = str(_TEST_TMP / "backups")

from app.core.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_database  # noqa: E402


@pytest.fixture(scope="session")
def test_engine():
    engine = create_engine(
        os.environ["DATABASE_URL"],
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture(scope="session")
def SessionTesting(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, autocommit=False, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def seeded_db(SessionTesting):
    db = SessionTesting()
    try:
        seed_database(db, train_ml=True)
    finally:
        db.close()


@pytest.fixture()
def db_session(SessionTesting):
    db = SessionTesting()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(SessionTesting):
    def override_get_db():
        db = SessionTesting()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers(client):
    def _login(username: str = "admin", password: str = "FactoryMind@2026"):
        res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert res.status_code == 200, res.text
        token = res.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _login
