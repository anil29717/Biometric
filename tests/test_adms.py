"""
ADMS protocol receiver tests using a simulated device client.

These tests validate server behavior against the implemented simulator protocol
profile. They are NOT a substitute for physical ZKTeco K40 / K40 Pro testing.
"""

from __future__ import annotations


def test_handshake_options(client):
    response = client.get("/iclock/cdata", params={"SN": "SIM-HS-001", "options": "all"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "GET OPTION FROM: SIM-HS-001" in response.text
    assert "Realtime=1" in response.text
    assert "Stamp=0" in response.text
    assert "Delay=5" in response.text


def test_heartbeat_getrequest(client, sample_device):
    response = client.get("/iclock/getrequest", params={"SN": sample_device["serial_number"]})
    assert response.status_code == 200
    assert response.text.strip() == "OK"


def test_attlog_post_creates_records(client, sample_device):
    body = "1001\t2026-12-04 08:00:00\t0\t1\t0\t0\t0\n"
    response = client.post(
        "/iclock/cdata",
        params={"SN": sample_device["serial_number"], "table": "ATTLOG", "Stamp": "1"},
        content=body,
    )
    assert response.status_code == 200
    assert "OK" in response.text

    attendance = client.get("/api/v1/attendance")
    assert attendance.json()["total"] >= 1
    record = attendance.json()["items"][0]
    assert record["punch_type"] == "CHECK_IN"
    assert record["verification_type"] == "FINGERPRINT"


def test_malformed_attlog_partial(client, sample_device):
    body = "bad-line-without-datetime\n2002\t2026-12-04 08:05:00\t0\t1\t0\t0\t0\n"
    response = client.post(
        "/iclock/cdata",
        params={"SN": sample_device["serial_number"], "table": "ATTLOG"},
        content=body,
    )
    assert response.status_code == 200
    assert "OK" in response.text

    logs = client.get(f"/api/v1/devices/{sample_device['id']}/logs")
    assert logs.status_code == 200
    assert any(item["processing_status"] in {"PARTIAL", "PROCESSED"} for item in logs.json())


def test_missing_serial_rejected(client):
    response = client.get("/iclock/cdata", params={"options": "all"})
    assert response.status_code == 400
    assert "ERROR" in response.text


def test_operlog_acknowledged_without_attendance(client, sample_device):
    before = client.get("/api/v1/attendance").json()["total"]
    response = client.post(
        "/iclock/cdata",
        params={"SN": sample_device["serial_number"], "table": "OPERLOG"},
        content="op data line\n",
    )
    assert response.status_code == 200
    assert response.text.strip().startswith("OK")
    after = client.get("/api/v1/attendance").json()["total"]
    assert after == before


def test_command_queue_delivery(client, sample_device):
    create = client.post(
        f"/api/v1/devices/{sample_device['id']}/commands",
        json={"command_type": "INFO"},
    )
    assert create.status_code == 201
    command = create.json()
    assert command["status"] == "PENDING"
    assert command["protocol_command"].startswith("C:")

    poll = client.get("/iclock/getrequest", params={"SN": sample_device["serial_number"]})
    assert poll.status_code == 200
    assert "INFO" in poll.text

    listed = client.get(f"/api/v1/devices/{sample_device['id']}/commands")
    assert listed.json()[0]["status"] == "DELIVERED"

    ack = client.post(
        "/iclock/devicecmd",
        params={"SN": sample_device["serial_number"]},
        content=f"ID={command['id']} Return=0",
    )
    assert ack.status_code == 200
    assert ack.text.strip() == "OK"

    detail = client.get(f"/api/v1/commands/{command['id']}")
    assert detail.json()["status"] == "ACKNOWLEDGED"


def test_unsupported_command_rejected(client, sample_device):
    response = client.post(
        f"/api/v1/devices/{sample_device['id']}/commands",
        json={"command_type": "DELETE_ALL_USERS"},
    )
    assert response.status_code == 400


def test_ping(client):
    response = client.get("/iclock/ping")
    assert response.status_code == 200
    assert response.text.strip() == "OK"


def test_auto_register_unknown_serial(client):
    response = client.get("/iclock/cdata", params={"SN": "AUTO-NEW-999", "options": "all"})
    assert response.status_code == 200
    devices = client.get("/api/v1/devices").json()["items"]
    assert any(item["serial_number"] == "AUTO-NEW-999" for item in devices)


def test_parser_unit_mapping():
    from app.protocols.adms.parser import ADMSParser

    parser = ADMSParser()
    result = parser.parse(
        "SN1",
        "55\t2026-12-04 12:00:00\t1\t15\t0\n",
        {"table": "ATTLOG"},
    )
    assert len(result.attendance_records) == 1
    record = result.attendance_records[0]
    assert record.punch_type == "CHECK_OUT"
    assert record.verification_type == "FACE"
    assert record.punch_timezone is None  # naive device-local timestamp preserved as unspecified
    assert record.to_json()["source"] == "BIOMETRIC_DEVICE"