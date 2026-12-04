#!/usr/bin/env bash
# Production bootstrap for Ubuntu/AWS after: git clone <repo> && cd biometric-server
# Usage:
#   chmod +x scripts/bootstrap.sh
#   ./scripts/bootstrap.sh
#   ./scripts/bootstrap.sh --domain attendance.example.com
#   ./scripts/bootstrap.sh --self-signed

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

DOMAIN=""
SELF_SIGNED=0
FORCE_ENV=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --domain)
      DOMAIN="${2:-}"
      shift 2
      ;;
    --self-signed)
      SELF_SIGNED=1
      shift
      ;;
    --force-env)
      FORCE_ENV=1
      shift
      ;;
    *)
      echo "Unknown argument: $1"
      echo "Usage: $0 [--domain FQDN] [--self-signed] [--force-env]"
      exit 1
      ;;
  esac
done

rand() {
  # URL-safe random secret
  openssl rand -base64 48 | tr -d '\n' | tr '+/' '-_' | cut -c1-48
}

echo "==> Biometric server production bootstrap"
echo "    Project: $ROOT_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker is not installed. See DEPLOYMENT.md"
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "ERROR: docker compose plugin is required"
  exit 1
fi

mkdir -p certs
chmod 700 certs || true

POSTGRES_PASSWORD="$(rand)"
API_KEY="$(rand)"
ADMIN_PASSWORD="$(rand)"
JWT_SECRET_KEY="$(rand)"
DEVICE_SHARED_SECRET="$(rand)"
ADMIN_USERNAME="admin"

PUBLIC_URL=""
if [[ -n "$DOMAIN" ]]; then
  PUBLIC_URL="https://${DOMAIN}"
fi

if [[ -f .env && "$FORCE_ENV" -ne 1 ]]; then
  echo "==> .env already exists (keeping it). Use --force-env to regenerate secrets."
else
  echo "==> Writing secure .env (not committed to git)"
  cat > .env <<EOF
APP_NAME=biometric-attendance-server
APP_ENV=production
DEBUG=false
LOG_LEVEL=INFO
DOCS_ENABLED=false

API_HOST=0.0.0.0
API_PORT=8000
PUBLIC_SERVER_URL=${PUBLIC_URL}
DEVICE_ONLINE_TIMEOUT_SECONDS=300
MAX_REQUEST_BODY_BYTES=1048576

POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=biometric
POSTGRES_USER=biometric
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
DATABASE_URL=postgresql+psycopg2://biometric:${POSTGRES_PASSWORD}@db:5432/biometric

AUTH_ENABLED=true
API_KEY=${API_KEY}
ADMIN_USERNAME=${ADMIN_USERNAME}
ADMIN_PASSWORD=${ADMIN_PASSWORD}
ADMIN_FORCE_PASSWORD_SYNC=true
JWT_SECRET_KEY=${JWT_SECRET_KEY}
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=60
SESSION_COOKIE_NAME=biometric_session
SESSION_COOKIE_SECURE=true
SESSION_COOKIE_SAMESITE=lax
ALLOW_INSECURE_COOKIES=false

DEVICE_SHARED_SECRET=${DEVICE_SHARED_SECRET}

RATE_LIMIT_ENABLED=true
RATE_LIMIT_DEFAULT=120/minute
LOGIN_RATE_LIMIT=10/minute

NGINX_HTTP_PORT=80
NGINX_HTTPS_PORT=443

# Set when admin UI is hosted on S3/CDN (see docs/BUCKET_FRONTEND.md)
CORS_ORIGINS=
EOF
  chmod 600 .env
fi

# Ensure production nginx config is active
if [[ -f nginx/default.prod.conf ]]; then
  cp nginx/default.prod.conf nginx/default.conf
fi

need_certs=0
if [[ ! -f certs/fullchain.pem || ! -f certs/privkey.pem ]]; then
  need_certs=1
fi

if [[ "$need_certs" -eq 1 || "$SELF_SIGNED" -eq 1 ]]; then
  CN="${DOMAIN:-localhost}"
  echo "==> Generating TLS certificate for CN=${CN}"
  openssl req -x509 -nodes -newkey rsa:2048 -days 825 \
    -keyout certs/privkey.pem \
    -out certs/fullchain.pem \
    -subj "/CN=${CN}" >/dev/null 2>&1
  chmod 640 certs/privkey.pem certs/fullchain.pem || true
  echo "    Self-signed cert created. For Let's Encrypt, replace files in ./certs/ (see DEPLOYMENT.md)."
fi

echo "==> Building React admin frontend"
if [[ -f frontend/package.json ]]; then
  (cd frontend && npm ci && npm run build)
fi

echo "==> Starting Docker Compose (production)"
docker compose up -d --build

echo "==> Waiting for API health"
for i in $(seq 1 40); do
  if docker compose exec -T api curl -fsS http://127.0.0.1:8000/health/ready >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

# Turn off forced password sync after first successful boot so later restarts
# do not keep rewriting the hash unexpectedly if operator rotates DB-only.
if grep -q '^ADMIN_FORCE_PASSWORD_SYNC=true' .env; then
  # Keep true for this first boot; operator can set false after confirming login.
  :
fi

echo
echo "=============================================="
echo " Bootstrap complete"
echo "=============================================="
if [[ -n "$PUBLIC_URL" ]]; then
  echo " Login URL : ${PUBLIC_URL}/login"
else
  echo " Login URL : https://<YOUR_SERVER_IP_OR_DNS>/login"
fi
echo " Username  : $(grep '^ADMIN_USERNAME=' .env | cut -d= -f2-)"
echo " Password  : $(grep '^ADMIN_PASSWORD=' .env | cut -d= -f2-)"
echo " API Key   : $(grep '^API_KEY=' .env | cut -d= -f2-)"
echo
echo " Machine setup values are also shown in Admin → Machine setup"
echo " After first login, set ADMIN_FORCE_PASSWORD_SYNC=false in .env"
echo " Security group/firewall must allow 80 and 443 (not 8000/5432)"
echo "=============================================="
