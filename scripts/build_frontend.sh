#!/usr/bin/env bash
# Build the React admin for S3/CDN (or nginx SPA).
# Usage:
#   ./scripts/build_frontend.sh
#   ./scripts/build_frontend.sh https://api.attendance.example.com
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR/frontend"

API_BASE="${1:-${VITE_API_BASE_URL:-}}"

if [[ -n "$API_BASE" ]]; then
  export VITE_API_BASE_URL="${API_BASE%/}"
  echo "==> Building SPA with VITE_API_BASE_URL=${VITE_API_BASE_URL}"
else
  unset VITE_API_BASE_URL || true
  echo "==> Building SPA with relative /api paths (same-origin / CloudFront)"
fi

npm ci
npm run build
echo "==> Output: $ROOT_DIR/frontend/dist"
