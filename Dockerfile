FROM node:24-bookworm-slim AS ui
WORKDIR /app
COPY . .
RUN npm ci && npm run build
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd --create-home pulse
COPY server server
COPY migrations migrations
COPY alembic.ini .
COPY --from=ui /app/dist dist
USER pulse
EXPOSE 8000
CMD ["sh","-c","alembic upgrade head && python -m server.seed && exec uvicorn server.main:app --host 0.0.0.0 --port 8000"]
