# Langfuse Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Instrument the `app/core/agent.py` factory with the Langfuse Python SDK to emit one trace per agent invocation — tagged by feature name — with child generations and tool spans, surfacing the trace ID in API responses for human evaluation.

**Architecture:** A new `app/core/observability.py` module holds a lazy Langfuse singleton that returns `None` when env vars are absent (no-op degradation). `create_agent()` gains a `feature_name` parameter; inner node closures share a mutable `ctx` dict that holds the active trace, reset at the start of each new invocation. The trace ID is stored in `MessagesState` and returned through the API response.

**Tech Stack:** Python 3.11, LangGraph, FastAPI, `langfuse` SDK (>=3.0.0), pytest, uv

## Global Constraints

- Python >= 3.11
- All new code lives under `app/core/` except the two one-line wiring changes in `app/features/calculator.py` and `app/api.py`
- Langfuse tracing must be a no-op (not raise) when `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` env vars are absent
- `feature_name` defaults to `"default"` so existing callers without the argument do not break
- `trace_id` defaults to `""` when Langfuse is disabled
- Run tests with: `pytest tests/ -v`
- Install/sync dependencies with: `uv sync`

---

### Task 1: Add Langfuse dependency, env config, and observability singleton

**Files:**
- Modify: `pyproject.toml`
- Create: `.env.example`
- Create: `app/core/observability.py`
- Create: `tests/test_observability.py`

**Interfaces:**
- Produces: `get_langfuse() -> Langfuse | None` — imported by `app/core/agent.py` in Task 2

---

- [ ] **Step 1: Write the failing test**

Create `tests/test_observability.py`:

```python
import os
import importlib


def test_get_langfuse_returns_none_without_env_vars():
    os.environ.pop("LANGFUSE_PUBLIC_KEY", None)
    os.environ.pop("LANGFUSE_SECRET_KEY", None)
    import app.core.observability as obs_module
    obs_module._client = None  # reset singleton in case a prior test cached it
    assert obs_module.get_langfuse() is None


def test_get_langfuse_is_importable():
    from app.core.observability import get_langfuse
    assert callable(get_langfuse)
```

- [ ] **Step 2: Run test to confirm it fails**

```bash
pytest tests/test_observability.py -v
```

Expected: `ModuleNotFoundError: No module named 'app.core.observability'`

- [ ] **Step 3: Add langfuse to pyproject.toml**

Open `pyproject.toml`. In the `dependencies` list, add:

```toml
"langfuse>=3.0.0",
```

The full dependencies section should look like:

```toml
dependencies = [
    "fastapi>=0.137.1",
    "langchain>=1.3.9",
    "langchain-anthropic>=1.4.6",
    "langchain-ollama>=1.1.0",
    "langchain-openai>=1.3.2",
    "langgraph>=1.2.5",
    "langfuse>=3.0.0",
    "python-dotenv>=1.2.2",
    "uvicorn[standard]>=0.49.0",
]
```

- [ ] **Step 4: Install the dependency**

```bash
uv sync
```

Expected: output ending in something like `Installed 1 package`

- [ ] **Step 5: Create app/core/observability.py**

```python
import os
from langfuse import Langfuse

_client: Langfuse | None = None


def get_langfuse() -> Langfuse | None:
    global _client
    if _client is not None:
        return _client
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY")
    if not public_key or not secret_key:
        return None
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
    _client = Langfuse(public_key=public_key, secret_key=secret_key, host=host)
    return _client
```

- [ ] **Step 6: Create .env.example**

```
# Langfuse observability (optional — tracing is skipped if these are absent)
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com
```

- [ ] **Step 7: Run tests to confirm they pass**

```bash
pytest tests/test_observability.py -v
```

Expected: both tests PASS

- [ ] **Step 8: Commit**

```bash
git add pyproject.toml uv.lock .env.example app/core/observability.py tests/test_observability.py
git commit -m "feat: add langfuse dependency and observability singleton"
```

---

### Task 2: Instrument agent.py — feature_name, trace lifecycle, MessagesState.trace_id

**Files:**
- Modify: `app/core/agent.py`
- Modify: `tests/test_core.py`

**Interfaces:**
- Consumes: `get_langfuse() -> Langfuse | None` from `app/core/observability` (Task 1)
- Produces:
  - `create_agent(tools: list, system_prompt: str = "You are a helpful assistant.", feature_name: str = "default")` — same return type (compiled LangGraph graph)
  - `MessagesState` gains `trace_id: str` field
  - Graph output dict gains key `"trace_id": str`

---

- [ ] **Step 1: Write the failing tests**

Open `tests/test_core.py` and append:

```python
def test_create_agent_accepts_feature_name():
    from app.core.agent import create_agent
    agent = create_agent(tools=[], feature_name="test-feature")
    assert agent is not None


def test_messages_state_has_trace_id():
    from app.core.agent import MessagesState
    assert "trace_id" in MessagesState.__annotations__
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_core.py -v
```

Expected: the two new tests FAIL (`TypeError: create_agent() got an unexpected keyword argument 'feature_name'` and `AssertionError`)

- [ ] **Step 3: Rewrite app/core/agent.py**

Replace the entire contents of `app/core/agent.py` with:

```python
import os
import operator
from typing import Literal
from typing_extensions import TypedDict, Annotated

from langchain_core.messages import AnyMessage, SystemMessage, ToolMessage

from langgraph.graph import StateGraph, START, END

from app.core.model import load_model
from app.core.observability import get_langfuse


class MessagesState(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    llm_calls: int
    trace_id: str


def create_agent(
    tools: list,
    system_prompt: str = "You are a helpful assistant.",
    feature_name: str = "default",
):
    model = load_model()
    model_with_tools = model.bind_tools(tools)
    tools_by_name = {t.name: t for t in tools}
    lf = get_langfuse()
    ctx: dict = {}
    generation_count: list[int] = [0]

    def llm_call(state: MessagesState):
        call_number = state.get("llm_calls", 0)

        if call_number == 0:
            ctx.clear()
            generation_count[0] = 0
            if lf:
                first_input = state["messages"][0].content if state["messages"] else ""
                ctx["trace"] = lf.trace(
                    name=feature_name,
                    input=first_input,
                    metadata={"feature_name": feature_name, "system_prompt": system_prompt},
                )

        generation_count[0] += 1
        input_messages = [{"role": "system", "content": system_prompt}] + [
            {"role": m.type, "content": m.content} for m in state["messages"]
        ]

        response = model_with_tools.invoke(
            [SystemMessage(content=system_prompt)] + state["messages"]
        )

        if lf and "trace" in ctx:
            usage_meta = response.usage_metadata or {}
            ctx["trace"].generation(
                name=f"llm_call_{generation_count[0]}",
                model=os.getenv("MODEL_NAME", "claude-sonnet-4-6"),
                input=input_messages,
                output=response.content or str(response.tool_calls),
                usage={
                    "input": usage_meta.get("input_tokens", 0),
                    "output": usage_meta.get("output_tokens", 0),
                },
            )

        return {
            "messages": [response],
            "llm_calls": call_number + 1,
            "trace_id": ctx["trace"].id if "trace" in ctx else "",
        }

    def tool_node(state: MessagesState):
        result = []
        for tool_call in state["messages"][-1].tool_calls:
            t = tools_by_name[tool_call["name"]]
            observation = t.invoke(tool_call["args"])
            result.append(
                ToolMessage(content=str(observation), tool_call_id=tool_call["id"])
            )
            if lf and "trace" in ctx:
                ctx["trace"].span(
                    name=f"{tool_call['name']}_{state.get('llm_calls', 0)}",
                    input={"tool": tool_call["name"], "args": tool_call["args"]},
                    output=str(observation),
                )
        return {"messages": result}

    def should_continue(state: MessagesState) -> Literal["tool_node", "__end__"]:
        if state["messages"][-1].tool_calls:
            return "tool_node"
        if lf and "trace" in ctx:
            ctx["trace"].update(
                output=state["messages"][-1].content,
                metadata={
                    "feature_name": feature_name,
                    "system_prompt": system_prompt,
                    "total_llm_calls": state.get("llm_calls", 0),
                },
            )
            lf.flush()
        return END

    builder = StateGraph(MessagesState)
    builder.add_node("llm_call", llm_call)
    builder.add_node("tool_node", tool_node)
    builder.add_edge(START, "llm_call")
    builder.add_conditional_edges("llm_call", should_continue, ["tool_node", END])
    builder.add_edge("tool_node", "llm_call")

    return builder.compile()
```

- [ ] **Step 4: Run tests to confirm they pass**

```bash
pytest tests/test_core.py -v
```

Expected: all 5 tests PASS (3 existing + 2 new)

- [ ] **Step 5: Commit**

```bash
git add app/core/agent.py tests/test_core.py
git commit -m "feat: instrument agent with langfuse traces, generations, and spans"
```

---

### Task 3: Wire feature_name in calculator.py and trace_id in API response

**Files:**
- Modify: `app/features/calculator.py`
- Modify: `app/api.py`
- Modify: `tests/test_api.py`

**Interfaces:**
- Consumes: `create_agent(..., feature_name: str)` from Task 2
- Consumes: `result["trace_id"]` from graph output (Task 2)
- Produces: `/calculator` response body gains `"trace_id": str`

---

- [ ] **Step 1: Write the failing test**

Open `tests/test_api.py`. The existing test uses `starlette.testclient.TestClient`. Append:

```python
def test_calculator_response_has_trace_id():
    from app.api import app
    from starlette.testclient import TestClient

    client = TestClient(app, raise_server_exceptions=False)
    # We only check shape, not a live LLM call, so mock the agent
    import unittest.mock as mock
    from langchain_core.messages import AIMessage

    fake_result = {
        "messages": [AIMessage(content="The answer is 5")],
        "llm_calls": 1,
        "trace_id": "test-trace-123",
    }
    with mock.patch("app.features.calculator.agent.invoke", return_value=fake_result):
        response = client.post("/calculator", json={"message": "what is 2+3"})

    assert response.status_code == 200
    body = response.json()
    assert "trace_id" in body
    assert body["trace_id"] == "test-trace-123"
```

- [ ] **Step 2: Run test to confirm it fails**

```bash
pytest tests/test_api.py::test_calculator_response_has_trace_id -v
```

Expected: FAIL (`KeyError: 'trace_id'` or `AssertionError`)

- [ ] **Step 3: Update app/features/calculator.py**

Open `app/features/calculator.py`. Change the `create_agent(...)` call at the bottom to:

```python
agent = create_agent(
    tools=[add, multiply, divide],
    system_prompt="You are a helpful assistant tasked with performing arithmetic on a set of inputs.",
    feature_name="calculator",
)
```

(Only the `feature_name="calculator"` line is new — everything else stays the same.)

- [ ] **Step 4: Update app/api.py**

Open `app/api.py`. Change the `/calculator` endpoint return statement from:

```python
    return {
        "response": result["messages"][-1].content,
        "llm_calls": result["llm_calls"],
    }
```

to:

```python
    return {
        "response": result["messages"][-1].content,
        "llm_calls": result["llm_calls"],
        "trace_id": result.get("trace_id", ""),
    }
```

- [ ] **Step 5: Run all tests to confirm everything passes**

```bash
pytest tests/ -v
```

Expected: all tests PASS

- [ ] **Step 6: Commit**

```bash
git add app/features/calculator.py app/api.py tests/test_api.py
git commit -m "feat: tag calculator traces with feature_name, return trace_id from API"
```
