"""Managed API key create / auth / revoke / expiry tests."""

from datetime import datetime, timedelta, timezone


def _login(client):
    return client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "admin-test-password"},
    )


def test_create_list_revoke_api_key(client, monkeypatch):
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "auth_enabled", True)
    # Keep non-production so session cookie is not Secure-only over HTTP TestClient
    monkeypatch.setattr(settings, "session_cookie_secure", False)

    login = _login(client)
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = client.post(
        "/api/v1/api-keys",
        headers=headers,
        json={
            "name": "HRMS A",
            "expires_at": (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(),
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "HRMS A"
    assert body["api_key"].startswith("bk_")
    raw = body["api_key"]
    key_id = body["id"]

    listed = client.get("/api/v1/api-keys", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    ok = client.get(
        "/api/v1/integrations/punches",
        headers={"X-API-Key": raw},
    )
    assert ok.status_code == 200

    revoked = client.delete(f"/api/v1/api-keys/{key_id}", headers=headers)
    assert revoked.status_code == 200
    assert revoked.json()["is_active"] is False

    # Drop session/JWT cookies so only the revoked X-API-Key is evaluated
    client.cookies.clear()
    denied = client.get(
        "/api/v1/integrations/punches",
        headers={"X-API-Key": raw},
    )
    assert denied.status_code == 401


def test_expired_api_key_rejected(client, monkeypatch, db_session):
    from app.config import get_settings
    from app.services.api_key_service import ApiKeyService

    settings = get_settings()
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "session_cookie_secure", False)

    service = ApiKeyService(db_session)
    row, raw = service.create(
        name="expired",
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        created_by="admin",
    )
    db_session.commit()
    assert row.id

    denied = client.get(
        "/api/v1/integrations/punches",
        headers={"X-API-Key": raw},
    )
    assert denied.status_code == 401
