# Server quick start (secure production)

Use this after pushing the project to GitHub. On your Ubuntu 24.04 AWS EC2:

## 1. Install Docker (once)

Follow `DEPLOYMENT.md` section “Install Docker Engine”, or:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg openssl git
# then install Docker Engine + compose plugin (see DEPLOYMENT.md)
```

Open security group / UFW: **22** (your IP), **80**, **443**.  
Do **not** open **8000** or **5432**.

## 2. Clone and bootstrap

```bash
git clone <YOUR_GITHUB_REPO_URL> biometric-server
cd biometric-server
chmod +x scripts/bootstrap.sh scripts/show_login.sh scripts/backup_db.sh

# With your public DNS (recommended):
./scripts/bootstrap.sh --domain attendance.example.com

# Or temporary self-signed TLS on the server IP:
./scripts/bootstrap.sh --self-signed
```

Bootstrap will:

1. Create a secure `.env` with random passwords (never committed)
2. Create TLS certs under `./certs/`
3. Build and start `db` + `api` + `nginx`
4. Seed the admin user
5. Print login username / password / API key

## 3. Login

Open:

```text
https://<your-domain-or-ip>/login
```

Use the username/password printed by bootstrap (also stored in `.env`).

Show again anytime:

```bash
./scripts/show_login.sh
```

After first successful login:

```bash
# optional hardening
sed -i 's/^ADMIN_FORCE_PASSWORD_SYNC=true/ADMIN_FORCE_PASSWORD_SYNC=false/' .env
docker compose up -d api
```

## 4. Configure biometric machines

1. Admin → **Devices** → register serial number  
2. Admin → **Machine setup** → copy host / port / HTTPS values into the K40 Cloud/ADMS settings  
3. Enter **host only** on the machine (not `/iclock/...`)  
4. Watch Admin → **Punches** → Live

## 5. Security defaults enabled

- `APP_ENV=production`
- `AUTH_ENABLED=true`
- Random `POSTGRES_PASSWORD`, `API_KEY`, `ADMIN_PASSWORD`, `JWT_SECRET_KEY`, `DEVICE_SHARED_SECRET`
- Secure session cookies (`SESSION_COOKIE_SECURE=true`)
- Login rate limit
- Security headers (Nginx + API)
- Swagger docs disabled (`DOCS_ENABLED=false`)
- Postgres and FastAPI ports not published publicly
- Production startup refuses weak/placeholder secrets

## 6. Useful commands

```bash
docker compose ps
docker compose logs -f api nginx
docker compose restart
./scripts/backup_db.sh
```

## Optional: SPA on S3, API on the VM

```bash
# On the VM — API/nginx without embedded React
# Set CORS_ORIGINS=https://your-spa-origin in .env first
docker compose -f docker-compose.yml -f docker-compose.bucket.yml up -d --build

# On CI/laptop — build + upload
export VITE_API_BASE_URL=https://api.yourdomain.com
./scripts/deploy_frontend_s3.sh s3://your-admin-bucket
```

Details: [docs/BUCKET_FRONTEND.md](./docs/BUCKET_FRONTEND.md).

## Local Windows note

On your laptop keep using HTTP:

```powershell
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```
