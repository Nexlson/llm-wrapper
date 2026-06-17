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
