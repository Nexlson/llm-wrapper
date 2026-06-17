# Repo Structure Redesign — Design Spec

**Date:** 2026-06-17
**Scope:** Restructure Python source into an `app/` package; no behaviour changes

---

## Goal

Move all Python source into a single `app/` package with clear sub-directories for core infrastructure and features. The app's behaviour stays identical — only file locations and imports change.

---

## Target Structure

```
app/
  __init__.py
  api.py               ← FastAPI app instance + all routes
  core/
    __init__.py
    model.py           ← model loading from env vars (MODEL_PROVIDER, MODEL_NAME, etc.)
    agent.py           ← create_agent(tools, system_prompt) factory
  features/
    __init__.py
    calculator.py      ← math tools + calculator agent instance
main.py                ← thin entry point: imports app from app.api, runs uvicorn
docker-compose.yml
pyproject.toml
.env / .env.example
```

---

## File Responsibilities

| File | Single responsibility |
|---|---|
| `app/core/model.py` | Read env vars, return a configured LangChain chat model |
| `app/core/agent.py` | Accept tools + system prompt, return a compiled LangGraph agent |
| `app/features/calculator.py` | Define math tools, instantiate calculator agent |
| `app/api.py` | Define FastAPI app and all HTTP routes |
| `main.py` | Call `load_dotenv()`, import `app`, run uvicorn — nothing else |

---

## Files Removed

| File | Replaced by |
|---|---|
| `agent.py` (root) | `app/core/agent.py` + `app/core/model.py` |
| `features/` (root) | `app/features/` |
| `start.sh` | Already redundant with `pyproject.toml`'s `dev` script — deleted |

---

## Import Changes

| Old | New |
|---|---|
| `from agent import create_agent` | `from app.core.agent import create_agent` |
| `from features.calculator import agent` | `from app.features.calculator import agent` |
| `main.py` direct routes | `main.py` imports `app` from `app.api` |

---

## `main.py` After Restructure

```python
from dotenv import load_dotenv
load_dotenv()

from app.api import app

def run():
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

if __name__ == "__main__":
    run()
```

---

## Out of Scope

- No new features or routes
- No changes to `docker-compose.yml`, `pyproject.toml`, or `.env.example`
- No changes to agent logic, tools, or model configuration
