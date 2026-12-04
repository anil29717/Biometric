"""Health endpoint tests."""


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["hardware_compatibility"] == "PENDING_PHYSICAL_DEVICE_VERIFICATION"


def test_liveness(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "alive"


def test_readiness(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "version" in response.json()