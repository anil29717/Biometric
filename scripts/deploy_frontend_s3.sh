#!/usr/bin/env bash
# Upload frontend/dist to an S3 bucket (static website / CloudFront origin).
#
# Usage:
#   ./scripts/deploy_frontend_s3.sh s3://my-admin-bucket
#   ./scripts/deploy_frontend_s3.sh s3://my-admin-bucket --profile prod --region ap-south-1
#
# Optional env:
#   VITE_API_BASE_URL  — baked into the build before upload
#   CLOUDFRONT_DISTRIBUTION_ID — if set, create an invalidation after sync
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUCKET="${1:-}"
shift || true

if [[ -z "$BUCKET" || "$BUCKET" != s3://* ]]; then
  echo "Usage: $0 s3://bucket-name [--profile NAME] [--region REGION]"
  exit 1
fi

if ! command -v aws >/dev/null 2>&1; then
  echo "ERROR: aws CLI is required"
  exit 1
fi

echo "==> Building frontend"
"$ROOT_DIR/scripts/build_frontend.sh" "${VITE_API_BASE_URL:-}"

echo "==> Syncing to ${BUCKET}"
aws s3 sync "$ROOT_DIR/frontend/dist" "$BUCKET" \
  --delete \
  --cache-control "public,max-age=31536000,immutable" \
  --exclude "index.html" \
  "$@"

aws s3 cp "$ROOT_DIR/frontend/dist/index.html" "${BUCKET}/index.html" \
  --cache-control "public,max-age=0,must-revalidate" \
  --content-type "text/html" \
  "$@"

if [[ -n "${CLOUDFRONT_DISTRIBUTION_ID:-}" ]]; then
  echo "==> Invalidating CloudFront ${CLOUDFRONT_DISTRIBUTION_ID}"
  aws cloudfront create-invalidation \
    --distribution-id "$CLOUDFRONT_DISTRIBUTION_ID" \
    --paths "/*" \
    "$@"
fi

echo "==> Done. Configure the bucket/CloudFront for SPA fallback to /index.html"
