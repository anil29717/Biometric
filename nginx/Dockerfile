# Expects frontend/dist to be built first:
#   cd frontend && npm ci && npm run build
FROM nginx:1.27-alpine
COPY frontend/dist /usr/share/nginx/html
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=5 \
  CMD wget -qO- http://127.0.0.1/health/live || exit 1
