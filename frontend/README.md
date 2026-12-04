# Biometric Admin Frontend

React + Vite + Tailwind CSS admin UI for the biometric attendance server.

## Develop

Backend must be running (Docker on port 80):

```bash
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173/login

Vite proxies `/api`, `/iclock`, and `/health` to `http://127.0.0.1:80`.

## Production build (for Nginx image)

```bash
cd frontend
npm ci
npm run build
# creates frontend/dist — used by nginx/Dockerfile
```

Then:

```bash
docker compose up -d --build
```
