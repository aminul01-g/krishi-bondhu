FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    gcc \
    python3-dev \
    libpq-dev \
    libsqlite3-mod-spatialite \
    && rm -rf /var/lib/apt/lists/*

# Install heavy dependencies (CPU only)
COPY requirements-heavy.txt .
RUN pip install --no-cache-dir -r requirements-heavy.txt --extra-index-url https://download.pytorch.org/whl/cpu

# Install remaining dependencies
COPY requirements-lock.txt .
# --no-deps: requirements-lock.txt is a fully-resolved uv lockfile (every
# transitive dep is pinned), so pip must NOT re-resolve dependencies.
# Re-resolving would fail: crewai-tools 0.1.6 declares
# lancedb>=0.5.4,<0.6.0, which has no Python 3.11+ installable version, and
# nothing in this repo imports lancedb (see requirements.txt).
RUN pip install --no-cache-dir --no-deps -r requirements-lock.txt

COPY . .

EXPOSE 8000

CMD alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
