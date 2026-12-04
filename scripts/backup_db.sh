#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-/opt/biometric-backups}"
mkdir -p "$BACKUP_DIR"
FILE="$BACKUP_DIR/biometric_$(date +%F_%H%M%S).sql.gz"
cd "$ROOT_DIR"
docker compose exec -T db pg_dump -U "${POSTGRES_USER:-biometric}" -d "${POSTGRES_DB:-biometric}" | gzip > "$FILE"
echo "Wrote $FILE"