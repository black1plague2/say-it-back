# Stage 1: build the front end
FROM node:22-slim AS web
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python runtime serving the API and the built front end
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080 ENV=prod
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ /app/backend/
COPY eval/results.json /app/eval/results.json
COPY --from=web /build/frontend/dist /app/frontend/dist
RUN useradd --system --uid 10001 --no-create-home appuser && chown -R appuser /app
USER appuser
# Set at deploy time, no secrets in the image: GOOGLE_CLOUD_PROJECT, GEMINI_TEXT_MODEL.
# Credentials come from the platform's service account (Application Default Credentials).
EXPOSE 8080
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
