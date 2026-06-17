# Repo Structure Redesign — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move all Python source into an `app/` package with `core/` and `features/` sub-directories, no behaviour changes.

**Architecture:** Create `app/core/model.py` (model loading), `app/core/agent.py` (graph factory), `app/features/calculator.py` (tools + agent), and `app/api.py` (FastAPI routes). `main.py` at root becomes a thin uvicorn entry point. Old root-level `agent.py`, `features/`, and `start.sh` are deleted after the new structure is verified.

**Tech Stack:** Python 3.11, FastAPI, LangGraph, uv, pytest

## Global Constraints

- Package manager: `uv`
- `main.py` stays at repo root (uvicorn target: `main:app`)
- `pyproject.toml` `dev` script stays as `"main:run"` — no changes to `pyproject.toml`
- No changes to `docker-compose.yml`, `.env.example`, or agent/tool logic
- All new Python files live under `app/`

---

### Task 1: Create `app/core/` — model loading and agent factory

**Files:**
- Create: `app/__init__.py`
- Create: `app/core/__init__.py`
- Create: `app/core/model.py`
- Create: `app/core/agent.py`
- Create: `tests/__init__.py`
- Create: `tests/test_core.py`

**Interfaces:**
- Produces: `load_model() -> BaseChatModel` in `app.core.model`
- Produces: `create_agent(tools: list, system_prompt: str) -> CompiledGraph` in `app.core.agent`
- Produces: `MessagesState` TypedDict in `app.core.agent`

- [ ] **Step 1: Install pytest and httpx**

```bash
uv add --dev pytest httpx
```

Expected: pytest and httpx added to `pyproject.toml` dev dependencies.

- [ ] **Step 2: Write failing tests**

Create `tests/__init__.py` (empty), then create `tests/test_core.py`:

```python
def test_load_model_importable():
    from app.core.model import load_model
    assert callable(load_model)


def test_create_agent_importable():
    from app.core.agent import create_agent
    assert callable(create_agent)


def test_messages_state_importable():
    from app.core.agent import MessagesState
    assert MessagesState is not None
```

- [ ] **Step 3: Run tests — verify they fail**

```bash
uv run pytest tests/test_core.py -v
```

Expected: `ModuleNotFoundError: No module named 'app'`

- [ ] **Step 4: Create `app/__init__.py` and `app/core/__init__.py`**

```bash
mkdir -p app/core
touch app/__init__.py app/core/__init__.py
```

- [ ] **Step 5: Create `app/core/model.py`**

```python
import os

from langchain.chat_models import init_chat_model


def load_model():
    provider = os.getenv("MODEL_PROVIDER", "anthropic")
    model_name = os.getenv("MODEL_NAME", "claude-sonnet-4-6")
    extra = {}

    if provider == "lmstudio":
        provider = "openai"
        extra = {
            "base_url": os.getenv("LMSTUDIO_BASE_URL", "http://localhost:1234/v1"),
            "api_key": "lm-studio",
        }

    return init_chat_model(model_name, model_provider=provider, temperature=0, **extra)
```

- [ ] **Step 6: Create `app/core/agent.py`**

```python
import operator
from typing import Literal
from typing_extensions import TypedDict, Annotated

from langchain_core.messages import AnyMessage, SystemMessage, ToolMessage
from langgraph.graph import StateGraph, START, END

from app.core.model import load_model


class MessagesState(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    llm_calls: int


def create_agent(tools: list, system_prompt: str = "You are a helpful assistant."):
    model = load_model()
    model_with_tools = model.bind_tools(tools)
    tools_by_name = {t.name: t for t in tools}

    def llm_call(state: MessagesState):
        return {
            "messages": [
                model_with_tools.invoke(
                    [SystemMessage(content=system_prompt)] + state["messages"]
                )
            ],
            "llm_calls": state.get("llm_calls", 0) + 1,
        }

    def tool_node(state: MessagesState):
        result = []
        for tool_call in state["messages"][-1].tool_calls:
            t = tools_by_name[tool_call["name"]]
            observation = t.invoke(tool_call["args"])
            result.append(ToolMessage(content=str(observation), tool_call_id=tool_call["id"]))
        return {"messages": result}

    def should_continue(state: MessagesState) -> Literal["tool_node", "__end__"]:
        if state["messages"][-1].tool_calls:
            return "tool_node"
        return END

    builder = StateGraph(MessagesState)
    builder.add_node("llm_call", llm_call)
    builder.add_node("tool_node", tool_node)
    builder.add_edge(START, "llm_call")
    builder.add_conditional_edges("llm_call", should_continue, ["tool_node", END])
    builder.add_edge("tool_node", "llm_call")

    return builder.compile()
```

- [ ] **Step 7: Run tests — verify they pass**

```bash
uv run pytest tests/test_core.py -v
```

Expected:
```
PASSED tests/test_core.py::test_load_model_importable
PASSED tests/test_core.py::test_create_agent_importable
PASSED tests/test_core.py::test_messages_state_importable
3 passed
```

- [ ] **Step 8: Commit**

```bash
git add app/ tests/ pyproject.toml uv.lock
git commit -m "refactor: add app/core with model loading and agent factory"
```

---

### Task 2: Create `app/features/` and `app/api.py`, update `main.py`, remove old files

**Files:**
- Create: `app/features/__init__.py`
- Create: `app/features/calculator.py`
- Create: `app/api.py`
- Modify: `main.py`
- Delete: `agent.py` (root)
- Delete: `features/` directory (root)
- Delete: `start.sh`
- Create: `tests/test_api.py`

**Interfaces:**
- Consumes: `create_agent` from `app.core.agent` (Task 1)
- Produces: `app` FastAPI instance in `app.api`

- [ ] **Step 1: Write failing test**

Create `tests/test_api.py`:

```python
def test_health_endpoint():
    from app.api import app
    from starlette.testclient import TestClient

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 2: Run test — verify it fails**

```bash
uv run pytest tests/test_api.py -v
```

Expected: `ModuleNotFoundError: No module named 'app.api'`

- [ ] **Step 3: Create `app/features/__init__.py` and `app/features/calculator.py`**

```bash
mkdir -p app/features
touch app/features/__init__.py
```

Create `app/features/calculator.py`:

```python
from langchain_core.tools import tool

from app.core.agent import create_agent


@tool
def add(a: int, b: int) -> int:
    """Adds `a` and `b`.

    Args:
        a: First int
        b: Second int
    """
    return a + b


@tool
def multiply(a: int, b: int) -> int:
    """Multiply `a` and `b`.

    Args:
        a: First int
        b: Second int
    """
    return a * b


@tool
def divide(a: int, b: int) -> float:
    """Divide `a` by `b`.

    Args:
        a: First int
        b: Second int
    """
    return a / b


agent = create_agent(
    tools=[add, multiply, divide],
    system_prompt="You are a helpful assistant tasked with performing arithmetic on a set of inputs.",
)
```

- [ ] **Step 4: Create `app/api.py`**

```python
from fastapi import FastAPI
from pydantic import BaseModel
from langchain_core.messages import HumanMessage

from app.features.calculator import agent as calculator_agent

app = FastAPI(title="ai-wrapper", version="0.1.0")


class InvokeRequest(BaseModel):
    message: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/calculator")
def calculator(request: InvokeRequest):
    result = calculator_agent.invoke({"messages": [HumanMessage(content=request.message)]})
    return {
        "response": result["messages"][-1].content,
        "llm_calls": result["llm_calls"],
    }
```

- [ ] **Step 5: Update `main.py`**

Replace the entire contents of `main.py` with:

```python
from dotenv import load_dotenv
load_dotenv()

from app.api import app  # noqa: F401


def run():
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    run()
```

- [ ] **Step 6: Run test — verify it passes**

```bash
uv run pytest tests/test_api.py -v
```

Expected:
```
PASSED tests/test_api.py::test_health_endpoint
1 passed
```

- [ ] **Step 7: Run all tests**

```bash
uv run pytest tests/ -v
```

Expected: 4 passed, 0 failed.

- [ ] **Step 8: Delete old files**

```bash
rm agent.py start.sh
rm -rf features/
```

- [ ] **Step 9: Run all tests again to confirm nothing broke**

```bash
uv run pytest tests/ -v
```

Expected: 4 passed, 0 failed.

- [ ] **Step 10: Commit**

```bash
git add app/ tests/test_api.py main.py
git rm agent.py start.sh features/calculator.py features/__init__.py
git commit -m "refactor: move all source into app/ package, remove old root-level files"
```
