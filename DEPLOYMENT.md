# AWS EC2 Deployment Guide

**Fast path:** after cloning the repo, run `./scripts/bootstrap.sh --domain your.domain`  
See also [QUICKSTART_SERVER.md](./QUICKSTART_SERVER.md).

Target platform:

- AWS EC2
- **2 vCPU / 4 GB RAM / 50 GB gp3 SSD**
- **Ubuntu 24.04 LTS**
- Docker Engine + Compose plugin
- Nginx reverse proxy with TLS
- PostgreSQL 16 in Docker (not publicly exposed)

Hardware note: configure biometric devices to point at this server’s public hostname/IP using the vendor’s ADMS/Push cloud settings. Exact menu labels vary by firmware. Compatibility with ZKTeco K40 / K40 Pro remains **pending physical verification**.

---

## 1. Prerequisites on the EC2 instance

1. Launch Ubuntu 24.04 LTS.
2. Attach an Elastic IP (recommended for stable device configuration).
3. Open security group inbound rules:

| Port | Protocol | Source | Purpose |
|---|---|---|---|
| 22 | TCP | Your admin IP/CIDR only | SSH |
| 80 | TCP | `0.0.0.0/0` (or known device NATs) | HTTP / ACME |
| 443 | TCP | `0.0.0.0/0` (or known device NATs) | HTTPS / ADMS + APIs |

Do **not** open `5432` or `8000` in the security group.

4. Create a DNS A record (recommended), for example:

```text
attendance.example.com -> <Elastic IP>
```

---

## 2. Install Docker Engine (Ubuntu 24.04)

SSH into the instance:

```bash
sudo apt-get update
sudo apt-get upgrade -y
sudo apt-get install -y ca-certificates curl gnupg git openssl
```

Install Docker’s official repository:

```bash
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo \"$VERSION_CODENAME\") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
```

Enable Docker on boot:

```bash
sudo systemctl enable --now docker
sudo usermod -aG docker $USER
# log out and back in for group membership
docker version
docker compose version
```

---

## 3. Upload / clone the project

```bash
sudo mkdir -p /opt/biometric-server
sudo chown $USER:$USER /opt/biometric-server
cd /opt/biometric-server

# Option A: git clone
git clone <YOUR_REPO_URL> .

# Option B: scp/rsync from your workstation
# rsync -avz ./biometric-server/ user@ec2:/opt/biometric-server/
```

---

## 4. Configure environment variables

```bash
cd /opt/biometric-server
cp .env.example .env
chmod 600 .env
nano .env
```

Set at minimum:

```env
APP_ENV=production
DEBUG=false
AUTH_ENABLED=true

POSTGRES_DB=biometric
POSTGRES_USER=biometric
POSTGRES_PASSWORD=<long-random-password>
DATABASE_URL=postgresql+psycopg2://biometric:<long-random-password>@db:5432/biometric

API_KEY=<long-random-api-key>
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<long-random-admin-password>
JWT_SECRET_KEY=<long-random-jwt-secret>
DEVICE_SHARED_SECRET=<long-random-device-secret>

DEVICE_ONLINE_TIMEOUT_SECONDS=300
RATE_LIMIT_ENABLED=true
```

Generate secrets, for example:

```bash
openssl rand -hex 32
```

Never commit `.env` or bake secrets into the Docker image.

---

## 5. Host firewall (UFW)

```bash
sudo apt-get install -y ufw
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
```

---

## 6. TLS certificates (Let’s Encrypt)

### 6.1 Temporary HTTP-only bring-up (optional)

If you need containers running before certificates exist, temporarily use the HTTP config:

```bash
cp nginx/default.dev.conf nginx/default.conf
mkdir -p certs
# placeholder files so the HTTPS volume mount does not break if you keep default.conf
openssl req -x509 -nodes -newkey rsa:2048 -days 1 \
  -keyout certs/privkey.pem -out certs/fullchain.pem \
  -subj "/CN=localhost"
```

Prefer restoring `nginx/default.conf` (HTTPS) before production traffic.

### 6.2 Issue certificates with Certbot (host-based)

Install Certbot and obtain certificates while port 80 is free, or use webroot:

```bash
sudo apt-get install -y certbot
sudo systemctl stop nginx 2>/dev/null || true

# If Docker nginx is already bound to :80, stop compose first:
# docker compose stop nginx

sudo certbot certonly --standalone -d attendance.example.com
```

Copy certificates into the project mount:

```bash
sudo mkdir -p /opt/biometric-server/certs
sudo cp /etc/letsencrypt/live/attendance.example.com/fullchain.pem /opt/biometric-server/certs/fullchain.pem
sudo cp /etc/letsencrypt/live/attendance.example.com/privkey.pem /opt/biometric-server/certs/privkey.pem
sudo chown $USER:$USER /opt/biometric-server/certs/*.pem
chmod 640 /opt/biometric-server/certs/privkey.pem
```

Renewal hook example (`/etc/letsencrypt/renewal-hooks/deploy/reload-biometric-certs.sh`):

```bash
#!/bin/bash
set -euo pipefail
DOMAIN=attendance.example.com
DEST=/opt/biometric-server/certs
cp "/etc/letsencrypt/live/$DOMAIN/fullchain.pem" "$DEST/fullchain.pem"
cp "/etc/letsencrypt/live/$DOMAIN/privkey.pem" "$DEST/privkey.pem"
cd /opt/biometric-server && docker compose exec nginx nginx -s reload
```

```bash
sudo chmod +x /etc/letsencrypt/renewal-hooks/deploy/reload-biometric-certs.sh
```

Ensure `nginx/default.conf` is the HTTPS configuration, then continue.

---

## 7. Start the stack

```bash
cd /opt/biometric-server
docker compose pull
docker compose up -d --build
docker compose ps
```

Expected services:

- `biometric-db` (healthy, no host ports)
- `biometric-api` (healthy, no host ports)
- `biometric-nginx` (ports 80/443 published)

The API container runs `alembic upgrade head` on startup, then launches Uvicorn.

Manual migration (if needed):

```bash
docker compose exec api alembic upgrade head
docker compose exec api alembic current
```

---

## 8. Verify deployment

```bash
# health through Nginx
curl -fsS https://attendance.example.com/health
curl -fsS https://attendance.example.com/health/ready

# login / API key check
curl -fsS -H "X-API-Key: $API_KEY" https://attendance.example.com/api/v1/devices

# ADMS handshake (simulator / device)
curl -fsS "https://attendance.example.com/iclock/cdata?SN=TEST001&options=all"
```

Run the simulator from an admin workstation:

```bash
python scripts/simulate_device.py \
  --base-url https://attendance.example.com \
  --serial SIM-K40-001 \
  --api-key "$API_KEY"
```

Confirm:

1. Device appears in `GET /api/v1/devices`
2. Attendance appears in `GET /api/v1/attendance`
3. Duplicate retransmission does not create a second row
4. `GET /api/v1/devices/{id}/status` shows recent `last_seen_at`

---

## 9. Configure biometric devices (field)

Exact UI varies by firmware. Typical ADMS/Push settings:

1. Enable cloud / ADMS / Push communication
2. Server address: `attendance.example.com` (or Elastic IP)
3. Server port: `443` (HTTPS) or vendor-required port
4. Serial number must be unique and stable
5. Prefer HTTPS if the firmware supports it

After configuration, watch logs:

```bash
docker compose logs -f api nginx
```

If devices cannot set custom headers, they will still identify by serial number. Prefer registering devices via API and reviewing auto-registered units before trusting them in HRMS workflows. Serial number alone is not authentication.

---

## 10. Logs and troubleshooting

```bash
docker compose logs -f api
docker compose logs -f nginx
docker compose logs -f db

docker compose exec api curl -fsS http://127.0.0.1:8000/health/ready
docker compose exec db psql -U biometric -d biometric -c '\dt'
```

Common issues:

| Symptom | Check |
|---|---|
| Nginx fails to start | Missing `certs/fullchain.pem` / `privkey.pem` |
| API unhealthy | DB password mismatch in `.env` / `DATABASE_URL` |
| Device never appears | Security group / UFW / device server URL / SN query param |
| 401 on REST APIs | `AUTH_ENABLED=true` requires `X-API-Key` or JWT |
| Duplicates still appear | Confirm identical employee/time/type; inspect `deduplication_key` |

Raw protocol captures are in `raw_device_events` (sensitive headers redacted).

---

## 11. Restart and reboot behavior

Restart services:

```bash
cd /opt/biometric-server
docker compose restart
# or
docker compose up -d
```

Docker is enabled on boot (`systemctl enable docker`) and Compose services use `restart: unless-stopped`, so containers return after VM reboot.

Verify after reboot:

```bash
sudo reboot
# ...
docker compose -f /opt/biometric-server/docker-compose.yml ps
```

---

## 12. Application updates

```bash
cd /opt/biometric-server
git fetch && git pull   # or rsync new files
docker compose build api
docker compose up -d
docker compose exec api alembic upgrade head
docker compose ps
```

Roll back by checking out the previous release tag and rebuilding.

---

## 13. PostgreSQL backup

Logical backup:

```bash
mkdir -p /opt/biometric-backups
BACKUP_FILE=/opt/biometric-backups/biometric_$(date +%F_%H%M%S).sql.gz

docker compose exec -T db \
  pg_dump -U biometric -d biometric \
  | gzip > "$BACKUP_FILE"

ls -lh "$BACKUP_FILE"
```

Cron example (`crontab -e`):

```cron
0 2 * * * cd /opt/biometric-server && docker compose exec -T db pg_dump -U biometric -d biometric | gzip > /opt/biometric-backups/biometric_$(date +\%F).sql.gz
```

Retain off-instance copies (S3 recommended).

---

## 14. PostgreSQL restore

```bash
cd /opt/biometric-server
gunzip -c /opt/biometric-backups/biometric_YYYY-MM-DD.sql.gz \
  | docker compose exec -T db psql -U biometric -d biometric
```

For a clean restore into an empty database:

```bash
docker compose exec -T db \
  psql -U biometric -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='biometric' AND pid <> pg_backend_pid();"
docker compose exec -T db \
  psql -U biometric -d postgres -c "DROP DATABASE IF EXISTS biometric;"
docker compose exec -T db \
  psql -U biometric -d postgres -c "CREATE DATABASE biometric OWNER biometric;"
gunzip -c /opt/biometric-backups/biometric_YYYY-MM-DD.sql.gz \
  | docker compose exec -T db psql -U biometric -d biometric
```

---

## 15. Security hardening checklist

- [ ] Strong unique values for all secrets in `.env`
- [ ] `AUTH_ENABLED=true` in production
- [ ] SSH restricted to admin IPs
- [ ] Ports `5432` and `8000` closed publicly
- [ ] TLS certificates valid and auto-renewing
- [ ] Regular encrypted offsite DB backups
- [ ] Review auto-registered devices before HRMS trust
- [ ] Confirm physical device protocol behavior in a pilot ATM before fleet rollout

---

## 16. Resource guidance (2 vCPU / 4 GB)

This size is appropriate for dozens of devices with moderate punch volume.

Recommendations:

- Keep `DEBUG=false`
- Retain raw events; prune older `raw_device_events` periodically if disk grows
- Monitor disk use on the 50 GB volume
- Scale vertically or split DB if attendance volume becomes large

---

## 17. Post-deploy pilot plan (hardware)

1. Register one physical device serial via API
2. Point that device at the server
3. Capture `raw_device_events` for handshake, heartbeat, and ATTLOG
4. Compare parser output with the device’s local attendance log
5. Adjust parser mappings only with evidence from the captured payloads
6. Only then mark hardware compatibility as verified for that firmware version
