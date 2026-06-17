# Langfuse Local Docker Compose — Design Spec

**Date:** 2026-06-17  
**Scope:** Infrastructure only — no app code changes

---

## Goal

Add a local Langfuse v2 instance (+ Postgres) via Docker Compose so LLM traces can be inspected during development. No SDK integration yet; this is purely the observability backend.

---

## Architecture

Two containers, one named volume:

```
docker-compose.yml
  ├── langfuse   (langfuse/langfuse:2, port 3000)
  └── postgres   (postgres:16, internal only)

volumes:
  └── postgres_data  (persists traces across restarts)
```

Langfuse UI is the only exposed service — Postgres is internal to the Compose network.

---

## Files

| File | Purpose |
|---|---|
| `docker-compose.yml` | Defines langfuse + postgres services |
| `.env.example` | Documents required env vars with safe placeholder values |
| `.gitignore` (update) | Ensure `.env` is ignored |

No changes to `main.py`, `pyproject.toml`, or `start.sh`.

---

## Configuration

Required env vars (set in `.env`, documented in `.env.example`):

| Variable | Value |
|---|---|
| `POSTGRES_USER` | `postgres` |
| `POSTGRES_PASSWORD` | `postgres` (change for any shared env) |
| `POSTGRES_DB` | `langfuse` |
| `DATABASE_URL` | `postgresql://postgres:postgres@db:5432/langfuse` |
| `NEXTAUTH_URL` | `http://localhost:3000` |
| `NEXTAUTH_SECRET` | any random string ≥ 32 chars |
| `SALT` | any random string ≥ 32 chars |

---

## Behaviour

- `docker compose up -d` starts both services
- Langfuse UI available at `http://localhost:3000`
- Postgres data persists in `postgres_data` volume across restarts
- `docker compose down` stops services; data survives
- `docker compose down -v` destroys data (intentional reset)

---

## Out of Scope

- SDK wiring into FastAPI/LangGraph (future task)
- ClickHouse (not needed for local dev)
- Auth hardening (localhost only)
