"""Admin session login and integration endpoint tests."""


def test_login_sets_session_and_me(client):
    login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "admin-test-password"},
    )
    assert login.status_code == 200
    body = login.json()
    assert body["username"] == "admin"
    assert body["access_token"]
    assert "biometric_session" in login.cookies

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["username"] == "admin"


def test_login_rejects_bad_password(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrong"},
    )
    assert response.status_code == 401


def test_integration_add_device_and_pull_punches(client, sample_device):
    # Push a punch via ADMS simulator path
    serial = sample_device["serial_number"]
    client.post(
        f"/iclock/cdata?SN={serial}&table=ATTLOG&Stamp=1",
        content="EMP777\t2026-12-04 14:00:00\t0\t1\t0\t0\t0\n",
    )

    created = client.post(
        "/api/v1/integrations/devices",
        json={
            "serial_number": "INTEG-DEVICE-1",
            "device_name": "Integration Device",
            "location_name": "ATM-99",
        },
    )
    assert created.status_code == 201
    assert created.json()["serial_number"] == "INTEG-DEVICE-1"

    live = client.get("/api/v1/integrations/punches/live", params={"live_minutes": 120})
    assert live.status_code == 200
    assert live.json()["total"] >= 1

    punches = client.get(
        "/api/v1/integrations/punches",
        params={"device_serial": serial, "employee_code": "EMP777"},
    )
    assert punches.status_code == 200
    payload = punches.json()
    assert payload["total"] >= 1
    assert payload["items"][0]["employee_code"] == "EMP777"


def test_integration_with_api_key(client, monkeypatch):
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "app_env", "production")

    denied = client.get("/api/v1/integrations/punches")
    assert denied.status_code == 401

    ok = client.get(
        "/api/v1/integrations/punches",
        headers={"X-API-Key": settings.api_key},
    )
    assert ok.status_code == 200
