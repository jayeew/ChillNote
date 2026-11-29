FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend backend
COPY infra/migrations infra/migrations
COPY alembic.ini .
CMD ["uvicorn","backend.api:app","--host","0.0.0.0","--port","8173"]
