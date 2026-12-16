FROM python:3.12-slim

WORKDIR /app

# Install dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Run DB migrations then start the server. `exec` makes uvicorn PID 1: without it
# the shell is, and it swallows SIGTERM, so every pod sat out its whole shutdown
# grace period and was then killed (tests/test_graceful_shutdown.py).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
