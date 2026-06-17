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
    # ctx and generation_count are shared across invocations of the same agent — not safe for concurrent use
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

        response = model_with_tools.invoke(
            [SystemMessage(content=system_prompt)] + state["messages"]
        )

        if lf and "trace" in ctx:
            input_messages = [{"role": "system", "content": system_prompt}] + [
                {"role": m.type, "content": m.content} for m in state["messages"]
            ]
            usage_meta = response.usage_metadata or {}
            ctx["trace"].generation(
                name=f"llm_call_{generation_count[0]}",
                model=os.getenv("MODEL_NAME", "claude-sonnet-4-6"),
                input=input_messages,
                output=response.content or str(response.tool_calls),
                usage_details={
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
