#!/usr/bin/env python3
"""
Mock biometric device simulator for ADMS / iClock endpoints.

IMPORTANT:
  This script simulates commonly observed Push/ADMS HTTP exchanges.
  Successful runs validate server handling of the simulator profile only.
  They do NOT prove compatibility with physical ZKTeco K40 / K40 Pro firmware.

Usage:
  python scripts/simulate_device.py --base-url http://127.0.0.1:8000
  python scripts/simulate_device.py --base-url https://attendance.example.com --insecure
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.protocols.simulator import ADMSDeviceSimulator, SimulatedPunch


def register_via_api(base_url: str, serial: str, api_key: str | None, verify: bool) -> None:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    payload = {
        "serial_number": serial,
        "device_name": "Simulated K40",
        "model": "K40-SIMULATOR",
        "location_name": "ATM-SIM-01",
        "protocol": "adms",
        "notes": "Created by simulate_device.py — not a physical device",
    }
    with httpx.Client(base_url=base_url, verify=verify, timeout=30.0) as client:
        response = client.post("/api/v1/devices", json=payload, headers=headers)
        if response.status_code in (200, 201):
            print(f"[ok] Registered device via API: {response.json()['id']}")
        elif response.status_code == 409:
            print("[ok] Device already registered")
        elif response.status_code == 401:
            print("[warn] API auth required for registration; device may auto-register on first ADMS contact")
        else:
            print(f"[warn] Registration response {response.status_code}: {response.text}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Simulate an ADMS biometric device")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--serial", default="SIM-K40-001")
    parser.add_argument("--api-key", default=None, help="Optional X-API-Key for REST registration")
    parser.add_argument("--device-secret", default=None, help="Optional X-Device-Secret")
    parser.add_argument("--insecure", action="store_true", help="Skip TLS certificate verification")
    parser.add_argument("--offline-seconds", type=int, default=0, help="Sleep to simulate offline gap")
    args = parser.parse_args()

    verify = not args.insecure
    print("=" * 72)
    print("ADMS DEVICE SIMULATOR")
    print("Results are SIMULATED — hardware compatibility remains PENDING.")
    print("=" * 72)
    print(f"Target : {args.base_url}")
    print(f"Serial : {args.serial}")
    print()

    register_via_api(args.base_url, args.serial, args.api_key, verify)

    sim = ADMSDeviceSimulator(
        base_url=args.base_url,
        serial_number=args.serial,
        device_secret=args.device_secret,
    )
    # Rebuild client with TLS verify flag
    sim.client.close()
    sim.client = httpx.Client(base_url=args.base_url, timeout=30.0, verify=verify)

    try:
        print("\n[1] Handshake GET /iclock/cdata?options=all")
        hs = sim.handshake()
        print(f"    status={hs.status_code}")
        print("    acknowledgement:")
        print("    " + hs.text.replace("\n", "\n    "))

        print("\n[2] Heartbeat GET /iclock/getrequest")
        hb = sim.heartbeat()
        print(f"    status={hb.status_code} body={hb.text!r}")

        now = datetime.now().replace(microsecond=0)
        punches = [
            SimulatedPunch("EMP1001", now - timedelta(minutes=30), status="0", verify="1"),
            SimulatedPunch("EMP1002", now - timedelta(minutes=25), status="0", verify="15"),
            SimulatedPunch("EMP1001", now - timedelta(minutes=5), status="1", verify="1"),
        ]
        print("\n[3] Push attendance POST /iclock/cdata?table=ATTLOG")
        att = sim.push_attendance(punches)
        print(f"    status={att.status_code} body={att.text!r}")

        print("\n[4] Duplicate punch retransmission (dedupe check)")
        dup = sim.push_attendance([punches[0]])
        print(f"    status={dup.status_code} body={dup.text!r}")

        print("\n[5] Malformed ATTLOG line")
        bad = sim.push_raw("ATTLOG", "NOT_A_VALID_LINE\nEMP9999\t2026-12-04 12:00:00\t0\t1\t0\t0\t0\n")
        print(f"    status={bad.status_code} body={bad.text!r}")

        if args.offline_seconds > 0:
            print(f"\n[6] Simulating offline for {args.offline_seconds}s")
            time.sleep(args.offline_seconds)
            print("    Device back online — sending heartbeat")
            print(f"    body={sim.heartbeat().text!r}")

        print("\n[7] Command poll")
        poll = sim.heartbeat()
        print(f"    status={poll.status_code} body={poll.text!r}")

        print("\nDone. Query REST APIs for normalized JSON attendance records.")
        print("Reminder: simulator success != physical device certification.")
        return 0
    finally:
        sim.close()


if __name__ == "__main__":
    raise SystemExit(main())
