# Centralized Biometric Attendance Server

Production-oriented FastAPI backend that receives attendance events from ZKTeco-compatible biometric devices over an **ADMS / Push (iClock)** HTTP protocol profile, stores them in PostgreSQL, and exposes authenticated REST APIs for HRMS integration.

## Hardware compatibility status

**PENDING physical device verification.**

This project implements an ADMS/iClock-compatible HTTP receiver based on commonly documented Push protocol patterns (plain-text ATTLOG payloads, `/iclock/*` endpoints, protocol acknowledgements). It has been validated with an included **device simulator**, not with a physical ZKTeco K40 / K40 Pro unit.

Do not treat simulator success as firmware certification. Field verification against the exact device firmware is required before production rollout.

## What this system does

1. Receives device HTTP requests over ADMS/Push endpoints
2. Identifies devices by **serial number** (never by public IP / NAT address)
3. Preserves raw request bodies and filtered headers
4. Parses protocol-specific text payloads
5. Normalizes attendance into internal JSON
6. Stores records in PostgreSQL with deduplication
7. Tracks device online/offline and last communication
8. Queues server-side commands for device polling where supported
9. Exposes secure REST APIs for HRMS consumers

## Technology stack

| Layer | Choice |
|---|---|
| Runtime | Python 3.12+ |
| API | FastAPI + Uvicorn |
| ORM / migrations | SQLAlchemy 2 + Alembic |
| Database | PostgreSQL 16+ |
| Admin UI | React + Vite + Tailwind |
| Edge | Nginx (TLS + SPA) |
| Packaging | Docker + Docker Compose |
| Tests | Pytest + HTTPX + ADMS simulator |

## Project layout

```text
biometric-server/
├── app/                     # FastAPI backend
├── frontend/                # React admin UI
├── nginx/
├── migrations/
├── tests/
├── scripts/
├── Dockerfile
├── docker-compose.yml
├── DEPLOYMENT.md
└── .env.example
```

## ADMS endpoints (device-facing)

| Method | Path | Purpose |
|---|---|---|
| GET | `/iclock/cdata?SN=...&options=all` | Handshake / options |
| GET/POST | `/iclock/cdata?SN=...` | Heartbeat / attendance push |
| GET | `/iclock/getrequest?SN=...` | Command poll / heartbeat |
| POST | `/iclock/devicecmd?SN=...` | Command acknowledgement |
| GET | `/iclock/ping` | Connectivity probe |

Devices typically send **tab-delimited plain text**, not JSON. The server always preserves the raw payload and only emits normalized JSON after parsing.

Example ATTLOG line (simulator / common community format):

```text
EMP1001	2026-12-04 09:30:00	0	1	0	0	0
```

Normalized internal JSON example:

```json
{
  "device_serial": "DEVICE001",
  "employee_code": "EMP1001",
  "punch_datetime": "2026-12-04T09:30:00",
  "punch_type": "CHECK_IN",
  "verification_type": "FINGERPRINT",
  "source": "BIOMETRIC_DEVICE"
}
```

Naive device timestamps are preserved as unspecified timezone (`punch_timezone=null`). The server does not silently rewrite them to a site timezone.

## REST APIs (HRMS-facing)

All `/api/v1/*` routes require authentication when `AUTH_ENABLED=true`:

- Header `X-API-Key: <API_KEY>`, or
- Bearer JWT from `POST /api/v1/auth/login`

### Devices

- `GET /api/v1/devices`
- `POST /api/v1/devices`
- `GET /api/v1/devices/{id}`
- `PATCH /api/v1/devices/{id}`
- `GET /api/v1/devices/{id}/status`
- `GET /api/v1/devices/{id}/logs`

### Attendance

- `GET /api/v1/attendance`
- `GET /api/v1/attendance/{record_id}`
- `GET /api/v1/attendance/device/{device_id}`
- `GET /api/v1/attendance/employee/{employee_code}`

Filters: `start_date`, `end_date`, `employee_code`, `device_id`, `location_name`, `page`, `page_size`

### Commands

- `POST /api/v1/devices/{id}/commands`
- `GET /api/v1/devices/{id}/commands`
- `GET /api/v1/devices/{id}/supported-commands`
- `GET /api/v1/commands/{command_id}`

Supported ADMS command types (firmware-dependent): `REBOOT`, `INFO`, `CLEAR_LOG`, `CHECK`

### Health

- `GET /health`
- `GET /health/live`
- `GET /health/ready`

## Quick start on a server (secure)

After `git clone` on Ubuntu/AWS:

```bash
chmod +x scripts/bootstrap.sh
./scripts/bootstrap.sh --domain attendance.example.com
# login URL + password are printed at the end
```

Full steps: **[QUICKSTART_SERVER.md](./QUICKSTART_SERVER.md)** and **[DEPLOYMENT.md](./DEPLOYMENT.md)**.

## Frontend (React + Vite + Tailwind)

Admin UI lives in `frontend/` and talks to the existing FastAPI backend.

```bash
cd frontend
npm install
npm run dev
# http://127.0.0.1:5173  (proxies /api to the local API)
```

### SPA on S3 + API/Postgres in Docker

```bash
# VM: API edge without embedded SPA
docker compose -f docker-compose.yml -f docker-compose.bucket.yml up -d --build

# Laptop/CI: build with API URL and sync to bucket
export VITE_API_BASE_URL=https://api.attendance.example.com
./scripts/deploy_frontend_s3.sh s3://your-admin-bucket
```

Full steps: **[docs/BUCKET_FRONTEND.md](./docs/BUCKET_FRONTEND.md)**.

## Local development (Docker, HTTP)

```bash
cp .env.example .env
# use APP_ENV=development, AUTH_ENABLED as needed, SESSION_COOKIE_SECURE=false

docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

Open http://127.0.0.1/login

Only ports **80/443** (or HTTP via the dev overlay) are published. PostgreSQL (`5432`) and FastAPI (`8000`) stay internal.

## Local development without Docker

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# point DATABASE_URL at a local PostgreSQL 16 instance
cp .env.example .env
# set AUTH_ENABLED=false for local exploration

alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Device simulator

```bash
# with API running locally
python scripts/simulate_device.py --base-url http://127.0.0.1:8000

# optional API registration when AUTH is enabled
python scripts/simulate_device.py --base-url http://127.0.0.1:8000 --api-key "$API_KEY"
```

The simulator:

- performs handshake / heartbeat
- pushes multi-employee attendance
- retransmits duplicates
- sends malformed lines
- can simulate an offline gap

## Tests

```bash
pip install -r requirements.txt
pytest -q
```

Tests use an in-memory SQLite database and the ADMS simulator profile. Passing tests confirm application logic, not physical hardware support.

## Security notes

- Serial number identifies a device; it is **not** authentication by itself
- Optional per-device credential (`device_credential`) is stored hashed
- Optional `X-Device-Secret` header can match the global `DEVICE_SHARED_SECRET` or per-device secret
- API keys / JWTs protect HRMS REST APIs in production (`AUTH_ENABLED=true`)
- Sensitive headers are redacted in `raw_device_events`
- Fingerprint templates and biometric images are never stored
- Do not expose PostgreSQL or the FastAPI container port publicly

## AWS deployment

See **[DEPLOYMENT.md](./DEPLOYMENT.md)** for Ubuntu 24.04 EC2 setup, firewall, TLS/Let’s Encrypt, migrations, backups, and upgrades.

## Extending to other device models

Add a new package under `app/protocols/<vendor>/` implementing the interfaces in `app/protocols/base.py`, then register its router in `app/main.py`. Keep ADMS-specific parsing isolated in `app/protocols/adms/`.

## Acceptance checklist (initial deployment)

- [x] Docker Compose starts api, db, nginx
- [x] PostgreSQL data uses a persistent volume
- [x] Simulator can send attendance events
- [x] Attendance is parsed and stored
- [x] Duplicates are suppressed via `deduplication_key`
- [x] Device status / last_seen updates
- [x] REST APIs return normalized JSON
- [x] API authentication available for production
- [x] Internal services not published publicly
- [x] Automated tests included
- [x] Deployment documentation included
- [ ] **Physical K40 / K40 Pro firmware verification (outstanding)**
