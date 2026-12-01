# One container: builds the website, then serves it and the API together from FastAPI.
# Build: docker build -t homeconnect .     Run: docker run -p 8000:8000 -v homeconnect-data:/data homeconnect

FROM node:20-alpine AS web
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY --from=web /app/frontend/dist frontend/dist
WORKDIR /app/backend
# the database lives on a volume so accounts and reviews survive restarts and redeploys
ENV HC_DB=/data/app.db COOKIE_SECURE=1
VOLUME /data
EXPOSE 8000
CMD ["sh", "-c", "uvicorn server:root --host 0.0.0.0 --port ${PORT:-8000}"]
