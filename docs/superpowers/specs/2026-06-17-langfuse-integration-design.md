# Langfuse Integration Design

**Date:** 2026-06-17  
**Status:** Approved  
**Scope:** `app/core/` — observability, tracing, prompt metadata, and human evaluation support

---

## Goal

Integrate Langfuse into the `ai-wrapper` project using the manual Langfuse Python SDK to provide:

- **Observations & Traces** — every agent invocation produces one trace with child generation and span nodes
- **Prompt metadata** — system prompts logged as trace metadata (code-managed, not Langfuse-managed)
- **Feature differentiation** — each feature (e.g. `calculator`) is identified by a `feature_name` tag on its traces
- **Human evaluation** — trace IDs surfaced in API responses so reviewers can score traces in the Langfuse dashboard

---

## Architecture

### New file: `app/core/observability.py`

Owns the `Langfuse` client singleton. Initialized once from environment variables. Exposes a single function:

```python
def get_langfuse() -> Langfuse | None
```

Returns `None` if env vars are missing — all callers treat `None` as a no-op. This ensures the agent works normally in local dev and tests without any mocking or credentials.

### Modified file: `app/core/agent.py`

`create_agent()` gains one new parameter:

```python
def create_agent(tools: list, system_prompt: str = "You are a helpful assistant.", feature_name: str = "default")
```

The three inner node functions become observability-aware using a shared closure dict `ctx = {}`:

- **`llm_call`** — creates a Langfuse trace on first call (stored in `ctx["trace"]`), then adds a `generation` child for every LLM invocation capturing model name, input messages, output, token usage, and system prompt as metadata
- **`tool_node`** — adds a `span` child to the active trace for each tool call, recording tool name, args, and result
- **`should_continue`** — when routing to `END`, finalizes the trace with the final output and flushes Langfuse

The compiled graph's return value gains a `trace_id` key populated from `ctx["trace"].id`.

### Modified file: `app/features/calculator.py`

One-line addition:

```python
agent = create_agent(
    tools=[add, multiply, divide],
    system_prompt="You are a helpful assistant tasked with performing arithmetic on a set of inputs.",
    feature_name="calculator",
)
```

### Modified file: `app/api.py`

The `/calculator` endpoint returns `trace_id` in its response:

```json
{
  "response": "The answer is 6",
  "llm_calls": 2,
  "trace_id": "abc-123"
}
```

### Modified file: `pyproject.toml`

`langfuse` added to `[project.dependencies]`.

### New file: `.env.example`

```
LANGFUSE_PUBLIC_KEY=pk-...
LANGFUSE_SECRET_KEY=sk-...
LANGFUSE_HOST=https://cloud.langfuse.com
```

---

## Trace Data Model

Each `agent.invoke()` call produces exactly one trace:

```
Trace  (name = feature_name)
├── metadata: { system_prompt, feature_name, total_llm_calls }
├── input:  first HumanMessage content
├── output: final AIMessage content
│
├── Generation  (name = "llm_call_1")
│   ├── model:  e.g. "claude-sonnet-4-6"
│   ├── input:  [system + conversation messages]
│   ├── output: AI response text or tool_call
│   └── usage:  { input_tokens, output_tokens }
│
├── Span  (name = "tool_node_1")      ← present if tools were called
│   ├── input:  { tool: "add", args: { a: 2, b: 3 } }
│   └── output: "5"
│
└── Generation  (name = "llm_call_2") ← present if loop continued
    └── ...
```

---

## Trace Lifecycle

1. First `llm_call` node creates `ctx["trace"]` via `langfuse.trace(name=feature_name, input=..., metadata={system_prompt, feature_name})`
2. Each `llm_call` adds a child `trace.generation(name="llm_call_N", ...)`
3. Each `tool_node` adds a child `trace.span(name="tool_node_N", ...)` per tool call
4. `should_continue` returning `END` calls `ctx["trace"].update(output=..., metadata={..., total_llm_calls: N})` then `langfuse.flush()`
5. `trace.id` is stored in `ctx["trace_id"]` and surfaced in the graph output

---

## Configuration

| Env var | Required | Default | Purpose |
|---|---|---|---|
| `LANGFUSE_PUBLIC_KEY` | Yes (for tracing) | — | Langfuse project public key |
| `LANGFUSE_SECRET_KEY` | Yes (for tracing) | — | Langfuse project secret key |
| `LANGFUSE_HOST` | No | `https://cloud.langfuse.com` | Override for self-hosted instances |

If any required key is absent, `get_langfuse()` returns `None` and all tracing is silently skipped.

---

## Evaluation

No automated scoring is implemented. Trace IDs are returned in API responses. Human reviewers open the Langfuse dashboard, locate the trace by ID or by `feature_name` filter, and submit scores manually via the UI.

The `trace_id` in the API response is the hook for future programmatic scoring if needed.

---

## Out of Scope

- Langfuse-managed prompt versions (prompts remain in Python code)
- LLM-as-judge automated scoring
- Dataset creation or experiment tracking
- Changes to any file outside `app/core/`, `app/features/calculator.py`, `app/api.py`, `pyproject.toml`, `.env.example`
