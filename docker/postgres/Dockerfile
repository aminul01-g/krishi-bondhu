# PostgreSQL 15 with PostGIS *and* pgvector.
# Plain postgres:15 / pgvector images each miss one extension that this
# project's migrations require (0007 creates both `postgis` and `vector`).
FROM postgis/postgis:15-3.4

RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-15-pgvector \
    && rm -rf /var/lib/apt/lists/*
