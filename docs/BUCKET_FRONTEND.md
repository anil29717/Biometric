# Frontend on S3 / CDN + API/Postgres in Docker

Split hosting:

| Layer | Where |
|---|---|
| React admin (`frontend/dist`) | S3 (+ CloudFront recommended) |
| FastAPI + Nginx edge | Docker on the VM |
| PostgreSQL | Docker on the VM (internal only) |
| Devices (`/iclock/*`) | Always the **API** host — never the bucket |

## 1. Backend on the VM

```bash
cd biometric-server
cp .env.example .env
# edit secrets, then set:
#   PUBLIC_SERVER_URL=https://api.attendance.example.com
#   CORS_ORIGINS=https://admin.attendance.example.com
#   SESSION_COOKIE_SECURE=true
#   SESSION_COOKIE_SAMESITE=none   # optional; auto when CORS_ORIGINS is set

# TLS certs in ./certs/ (see DEPLOYMENT.md)
chmod +x scripts/*.sh
docker compose -f docker-compose.yml -f docker-compose.bucket.yml up -d --build
docker compose exec api alembic upgrade head
```

Open security group: **22, 80, 443**. Do not open **5432** or **8000**.

Point DNS `api.attendance.example.com` → VM Elastic IP.

## 2. Build and upload the SPA

```bash
# Bake the API origin into the build
export VITE_API_BASE_URL=https://api.attendance.example.com

chmod +x scripts/build_frontend.sh scripts/deploy_frontend_s3.sh
./scripts/deploy_frontend_s3.sh s3://your-admin-bucket --region ap-south-1

# optional cache bust:
# CLOUDFRONT_DISTRIBUTION_ID=EXXXXX ./scripts/deploy_frontend_s3.sh s3://your-admin-bucket
```

Or build only:

```bash
./scripts/build_frontend.sh https://api.attendance.example.com
# then upload frontend/dist with your own tool
```

## 3. S3 / CloudFront SPA settings

- Enable static website hosting **or** CloudFront origin to the bucket
- Error / 403–404 fallback → `/index.html` (React Router)
- HTTPS on the SPA domain
- Set `CORS_ORIGINS` on the API to that exact SPA origin (scheme + host, no trailing slash)

## 4. Cookies / login

With the SPA on another origin:

- Browser sends session cookie to the **API** host on `fetch(..., { credentials: "include" })`
- API sets `SameSite=None; Secure` automatically when `CORS_ORIGINS` is non-empty
- Both UI and API must be HTTPS

## 5. Devices

Configure machines with **API** host + port from Admin → Setup (driven by `PUBLIC_SERVER_URL`), not the S3 website URL.

## 6. Same-origin alternative (CloudFront path routing)

If CloudFront serves `/` from S3 and proxies `/api/*` + `/iclock/*` to the VM:

1. Build **without** `VITE_API_BASE_URL` (relative paths)
2. Leave `CORS_ORIGINS` empty
3. Keep `SESSION_COOKIE_SAMESITE=lax`

## Useful commands

```bash
docker compose -f docker-compose.yml -f docker-compose.bucket.yml ps
docker compose -f docker-compose.yml -f docker-compose.bucket.yml logs -f api nginx
./scripts/show_login.sh
```
