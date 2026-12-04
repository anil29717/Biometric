"""Pytest fixtures using an isolated SQLite database.

NOTE: These tests exercise the application and a simulated ADMS client.
They do NOT prove physical ZKTeco K40 / K40 Pro hardware compatibility.
"""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Force development auth settings before app import.
os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("AUTH_ENABLED", "false")
os.environ.setdefault("DEBUG", "true")
os.environ.setdefault("API_KEY", "test-api-key")
os.environ.setdefault("ADMIN_USERNAME", "admin")
os.environ.setdefault("ADMIN_PASSWORD", "admin-test-password")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-key-not-for-production")
os.environ.setdefault("DEVICE_SHARED_SECRET", "test-device-secret")
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("POSTGRES_PASSWORD", "unused")

from app.config import get_settings
from app.database.base import Base
from app.database.session import get_db
from app.main import app
from app.models import *  # noqa: F401,F403

get_settings.cache_clear()


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    TestingSessionLocal = sessionmaker(bind=db_engine, autocommit=False, autoflush=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_headers():
    """Headers for endpoints when AUTH_ENABLED is re-enabled in a test."""
    return {"X-API-Key": "test-api-key"}


@pytest.fixture()
def sample_device(client):
    response = client.post(
        "/api/v1/devices",
        json={
            "serial_number": "SIM-K40-001",
            "device_name": "Simulator Device",
            "model": "K40-SIM",
            "location_name": "ATM-TEST-01",
            "protocol": "adms",
        },
    )
    assert response.status_code == 201
    return response.json()
