# One container with the frontend and the backend. Used for free hosting (see docs/deployment.md).
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend ./
ARG VITE_MAP_TILE_URL="" VITE_MAP_ATTRIBUTION=""
RUN npm run build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY ml ml
COPY simulation simulation
COPY database database
COPY --from=web /web/dist frontend/dist
COPY deployment/entrypoint.sh entrypoint.sh
RUN sed -i 's/\r$//' entrypoint.sh && chmod +x entrypoint.sh && useradd --create-home app \
    && mkdir -p backend/uploads && chown -R app backend/uploads
USER app
EXPOSE 8000
CMD ["./entrypoint.sh"]
