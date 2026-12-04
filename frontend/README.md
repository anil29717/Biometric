# Biometric Admin Frontend

React + Vite + Tailwind CSS admin UI for the biometric attendance server.

## Develop

Backend must be running (local API on `:8000` or Docker):

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173/login

Vite proxies `/api`, `/iclock`, and `/health` to `http://127.0.0.1:8000`.

## Production build (Nginx image, same origin)

```bash
cd frontend
npm ci
npm run build
# creates frontend/dist — used by nginx/Dockerfile
```

## Production build (S3 / CloudFront)

```bash
# Point the SPA at the API host
cp .env.production.example .env.production
# edit VITE_API_BASE_URL=https://api.yourdomain.com

npm ci
npm run build
```

Or from repo root:

```bash
./scripts/build_frontend.sh https://api.yourdomain.com
./scripts/deploy_frontend_s3.sh s3://your-admin-bucket
```

See [docs/BUCKET_FRONTEND.md](../docs/BUCKET_FRONTEND.md).
