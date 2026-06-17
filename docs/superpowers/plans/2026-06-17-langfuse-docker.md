# Langfuse Local Docker Compose — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a local Langfuse v2 + Postgres Docker Compose stack so LLM traces can be inspected during development.

**Architecture:** A single `docker-compose.yml` at the repo root defines two services — `langfuse` (the UI/API) and `db` (Postgres 16). Postgres is internal to the Compose network; only Langfuse is exposed on port 3000. A named volume persists Postgres data across restarts.

**Tech Stack:** Docker Compose v2, Langfuse v2 (`langfuse/langfuse:2`), Postgres 16

## Global Constraints

- Langfuse image: `langfuse/langfuse:2` (not v3 — no ClickHouse required)
- Postgres image: `postgres:16`
- Langfuse UI port: `3000`
- No changes to `main.py`, `pyproject.toml`, or `start.sh`
- Package manager: `uv`

---

### Task 1: Add Docker Compose infrastructure

**Files:**
- Create: `docker-compose.yml`
- Create: `.env.example`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `docker compose up -d` brings up Langfuse UI at `http://localhost:3000`

- [ ] **Step 1: Add `.env` to `.gitignore`**

Append to the existing `.gitignore`:

```
# Local environment
.env
```

- [ ] **Step 2: Create `.env.example`**

Create `.env.example` at the repo root:

```bash
# Copy this to .env and fill in values before running docker compose up
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=langfuse

# Must match POSTGRES_* values above
DATABASE_URL=postgresql://postgres:postgres@db:5432/langfuse

# Langfuse auth — set NEXTAUTH_URL to wherever the UI is served
NEXTAUTH_URL=http://localhost:3000

# Generate with: openssl rand -base64 32
NEXTAUTH_SECRET=change-me-at-least-32-characters-long!!
SALT=change-me-at-least-32-characters-long-too
```

- [ ] **Step 3: Copy `.env.example` to `.env`**

```bash
cp .env.example .env
```

Then open `.env` and replace `NEXTAUTH_SECRET` and `SALT` with actual random strings:

```bash
openssl rand -base64 32   # run twice — once for NEXTAUTH_SECRET, once for SALT
```

- [ ] **Step 4: Create `docker-compose.yml`**

Create `docker-compose.yml` at the repo root:

```yaml
services:
  langfuse:
    image: langfuse/langfuse:2
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "3000:3000"
    env_file:
      - .env

  db:
    image: postgres:16
    env_file:
      - .env
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 10

volumes:
  postgres_data:
```

- [ ] **Step 5: Validate the Compose file**

```bash
docker compose config
```

Expected: YAML printed with no errors. If you see `variable is not set` warnings, your `.env` is missing values — go back to Step 3.

- [ ] **Step 6: Start the stack**

```bash
docker compose up -d
```

Expected output (after pulling images on first run):

```
✔ Container ai-wrapper-db-1        Healthy
✔ Container ai-wrapper-langfuse-1  Started
```

- [ ] **Step 7: Verify Langfuse is reachable**

```bash
curl -s -o /dev/null -w "%{http_code}" http://localhost:3000
```

Expected: `200`

Then open `http://localhost:3000` in a browser — you should see the Langfuse sign-up/login page. Create an account (local only, no email verification).

- [ ] **Step 8: Commit**

```bash
git add docker-compose.yml .env.example .gitignore
git commit -m "chore: add Langfuse v2 + Postgres Docker Compose stack"
```

Note: `.env` is intentionally NOT staged — it's gitignored.
