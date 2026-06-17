from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from langchain_core.messages import HumanMessage
from langgraph.errors import GraphRecursionError

from app.core.observability import get_langfuse
from app.features.calculator import agent as calculator_agent

app = FastAPI(title="ai-wrapper", version="0.1.0")


class InvokeRequest(BaseModel):
    message: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/calculator")
def calculator(request: InvokeRequest):
    try:
        result = calculator_agent.invoke({"messages": [HumanMessage(content=request.message)]})
    except GraphRecursionError:
        lf = get_langfuse()
        if lf:
            lf.flush()
        raise HTTPException(status_code=422, detail="Agent exceeded maximum recursion limit")
    return {
        "response": result["messages"][-1].content,
        "llm_calls": result["llm_calls"],
        "trace_id": result.get("trace_id", ""),
    }
