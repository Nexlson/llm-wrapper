import operator
from typing import Literal
from typing_extensions import TypedDict, Annotated

from langchain_core.messages import AnyMessage, SystemMessage, ToolMessage
from langgraph.graph import StateGraph, START, END

from app.core.model import load_model
from app.core.observability import create_callback_handler


class MessagesState(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]
    llm_calls: int


class TracedAgent:
    def __init__(self, graph, feature_name: str):
        self._graph = graph
        self._feature_name = feature_name

    def invoke(self, input: dict, config=None, **kwargs) -> dict:
        handler = create_callback_handler()
        if handler:
            cfg = dict(config or {})
            cfg.setdefault("callbacks", [])
            cfg["callbacks"] = list(cfg["callbacks"]) + [handler]
            cfg["run_name"] = self._feature_name
            cfg.setdefault("metadata", {})
            cfg["metadata"] = {**cfg["metadata"], "langfuse_tags": [self._feature_name]}
            config = cfg
        result = self._graph.invoke(input, config, **kwargs)
        result["trace_id"] = handler.last_trace_id if handler else ""
        return result


def create_agent(
    tools: list,
    system_prompt: str = "You are a helpful assistant.",
    feature_name: str = "default",
):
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
            t = tools_by_name.get(tool_call["name"])
            if t is None:
                result.append(ToolMessage(content=f"Error: unknown tool '{tool_call['name']}'", tool_call_id=tool_call["id"]))
                continue
            try:
                observation = t.invoke(tool_call["args"])
            except Exception as e:
                result.append(ToolMessage(content=f"Error: {e}", tool_call_id=tool_call["id"]))
                continue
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

    return TracedAgent(builder.compile(), feature_name)
