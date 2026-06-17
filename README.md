# ai-wrapper

A FastAPI + LangGraph service that exposes AI agents as REST endpoints, with multi-provider model support and self-hosted observability via Langfuse.

## Features

- LangGraph agent with tool calling (add, multiply, divide)
- Switchable model backend: Anthropic, Ollama, or LM Studio
- Langfuse v3 tracing (self-hosted, optional)
- Docker Compose for the full stack

## Project structure

```
app/
  api.py              # FastAPI routes
  core/
    agent.py          # Reusable LangGraph agent factory
    model.py          # Multi-provider model loader
    tracing.py        # Langfuse callback handler (optional)
  features/
    calculator.py     # Math agent (add / multiply / divide)
tests/
main.py               # Entry point — loads .env before importing app
docker-compose.yml    # App + full Langfuse v3 stack
```

## Quick start

### Local (no Docker)

```bash
cp .env.example .env   # fill in ANTHROPIC_API_KEY at minimum
uv sync
uv run dev             # starts uvicorn on :8000 with hot reload
```

### Docker Compose

```bash
cp .env.example .env   # fill in values
docker compose up -d
```

The API is available at `http://localhost:8000`. Langfuse UI at `http://localhost:3000`.

## Environment variables

See [.env.example](.env.example) for the full list. Key ones:

| Variable | Description |
|---|---|
| `MODEL_PROVIDER` | `anthropic` (default), `ollama`, or `lmstudio` |
| `MODEL_NAME` | Model identifier (e.g. `claude-sonnet-4-6`) |
| `ANTHROPIC_API_KEY` | Required when `MODEL_PROVIDER=anthropic` |
| `LANGFUSE_PUBLIC_KEY` | Langfuse project public key (tracing optional) |
| `LANGFUSE_SECRET_KEY` | Langfuse project secret key |
| `LANGFUSE_HOST` | `http://langfuse-web:3000` (Docker) or `https://cloud.langfuse.com` |

## API

### `GET /health`

```bash
curl http://localhost:8000/health
# {"status":"ok"}
```

### `POST /calculator`

```bash
curl -X POST http://localhost:8000/calculator \
  -H "Content-Type: application/json" \
  -d '{"message": "What is (3 + 5) * 12?"}'
```

```json
{
  "response": "The result of (3 + 5) × 12 is 96.",
  "llm_calls": 2
}
```

## Model providers

**Anthropic** (default) — set `ANTHROPIC_API_KEY`.

**Ollama** — run Ollama locally, set `MODEL_PROVIDER=ollama` and `MODEL_NAME` to a tool-capable model (e.g. `llama3.2`, `qwen2.5`).

**LM Studio** — start the local server in LM Studio, set `MODEL_PROVIDER=lmstudio` and `LMSTUDIO_BASE_URL=http://localhost:1234/v1` (or `http://host.docker.internal:1234/v1` inside Docker).

## Tests

```bash
uv run pytest
```

## Langfuse setup

1. Start the stack: `docker compose up -d`
2. Open `http://localhost:3000`, create an account and project
3. Copy the project keys into `.env` (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`)
4. Set `LANGFUSE_HOST=http://langfuse-web:3000`
5. Recreate the api container: `docker compose up -d api`

Tracing is skipped automatically when the Langfuse keys are not set.
