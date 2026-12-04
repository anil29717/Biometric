"""Attendance API and ingestion tests."""


def _push_attlog(client, serial: str, body: str):
    return client.post(
        f"/iclock/cdata?SN={serial}&table=ATTLOG&Stamp=9999",
        content=body,
        headers={"Content-Type": "text/plain"},
    )


def test_attendance_ingest_and_query(client, sample_device):
    serial = sample_device["serial_number"]
    payload = (
        "EMP1001\t2026-12-04 09:30:00\t0\t1\t0\t0\t0\n"
        "EMP1002\t2026-12-04 09:35:00\t1\t15\t0\t0\t0\n"
    )
    response = _push_attlog(client, serial, payload)
    assert response.status_code == 200
    assert response.text.startswith("OK")
    assert response.headers["content-type"].startswith("text/plain")

    listing = client.get("/api/v1/attendance")
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 2
    codes = {item["employee_code"] for item in body["items"]}
    assert codes == {"EMP1001", "EMP1002"}

    first = body["items"][0]
    assert first["normalized_json"]["source"] == "BIOMETRIC_DEVICE"
    assert first["device_serial"] == serial

    by_employee = client.get("/api/v1/attendance/employee/EMP1001")
    assert by_employee.status_code == 200
    assert by_employee.json()["total"] == 1

    by_device = client.get(f"/api/v1/attendance/device/{sample_device['id']}")
    assert by_device.status_code == 200
    assert by_device.json()["total"] == 2

    record_id = body["items"][0]["id"]
    single = client.get(f"/api/v1/attendance/{record_id}")
    assert single.status_code == 200
    assert single.json()["id"] == record_id


def test_duplicate_punches_deduplicated(client, sample_device):
    serial = sample_device["serial_number"]
    line = "EMP2001\t2026-12-04 10:00:00\t0\t1\t0\t0\t0\n"

    first = _push_attlog(client, serial, line)
    second = _push_attlog(client, serial, line)
    assert first.status_code == 200
    assert second.status_code == 200

    listing = client.get("/api/v1/attendance", params={"employee_code": "EMP2001"})
    assert listing.json()["total"] == 1

    status = client.get(f"/api/v1/devices/{sample_device['id']}/status")
    assert status.json()["total_punches_received"] == 1


def test_attendance_filters(client, sample_device):
    serial = sample_device["serial_number"]
    _push_attlog(
        client,
        serial,
        "EMP3001\t2026-12-04 11:00:00\t0\t1\t0\t0\t0\n",
    )
    response = client.get(
        "/api/v1/attendance",
        params={
            "employee_code": "EMP3001",
            "device_id": sample_device["id"],
            "location_name": sample_device["location_name"],
            "start_date": "2026-12-04T00:00:00",
            "end_date": "2026-12-04T23:59:59",
        },
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1