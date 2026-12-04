"""Device API tests."""


def test_create_and_list_devices(client):
    create = client.post(
        "/api/v1/devices",
        json={
            "serial_number": "DEV-100",
            "device_name": "Lobby Device",
            "location_name": "HQ",
            "model": "K40",
        },
    )
    assert create.status_code == 201
    device = create.json()
    assert device["serial_number"] == "DEV-100"
    assert device["status"] == "UNKNOWN"

    listing = client.get("/api/v1/devices")
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["total"] >= 1
    assert any(item["serial_number"] == "DEV-100" for item in payload["items"])


def test_duplicate_serial_rejected(client, sample_device):
    response = client.post(
        "/api/v1/devices",
        json={"serial_number": sample_device["serial_number"]},
    )
    assert response.status_code == 409


def test_device_status(client, sample_device):
    response = client.get(f"/api/v1/devices/{sample_device['id']}/status")
    assert response.status_code == 200
    body = response.json()
    assert body["serial_number"] == sample_device["serial_number"]
    assert "online" in body
    assert "online_timeout_seconds" in body


def test_device_not_found(client):
    response = client.get("/api/v1/devices/99999")
    assert response.status_code == 404


def test_update_device(client, sample_device):
    response = client.patch(
        f"/api/v1/devices/{sample_device['id']}",
        json={"location_name": "ATM-UPDATED", "device_name": "Renamed"},
    )
    assert response.status_code == 200
    assert response.json()["location_name"] == "ATM-UPDATED"


def test_auth_required_when_enabled(client, monkeypatch):
    from app.config import get_settings
    from app.security import authentication

    settings = get_settings()
    monkeypatch.setattr(settings, "auth_enabled", True)
    monkeypatch.setattr(settings, "app_env", "production")

    response = client.get("/api/v1/devices")
    assert response.status_code == 401

    ok = client.get("/api/v1/devices", headers={"X-API-Key": settings.api_key})
    assert ok.status_code == 200

    # restore defaults for other tests
    get_settings.cache_clear()
    _ = authentication  # silence unused in some linters