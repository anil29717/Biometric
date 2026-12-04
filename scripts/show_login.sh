#!/usr/bin/env bash
# Print admin login details from local .env (never commit .env)
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"
if [[ ! -f .env ]]; then
  echo ".env missing. Run: ./scripts/bootstrap.sh"
  exit 1
fi
echo "Login URL : ${PUBLIC_SERVER_URL:-https://<server>}/admin/login.html (see PUBLIC_SERVER_URL in .env)"
grep -E '^(PUBLIC_SERVER_URL|ADMIN_USERNAME|ADMIN_PASSWORD|API_KEY)=' .env
