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
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b


agent = create_agent(
    tools=[add, multiply, divide],
    system_prompt=(
        "You are a calculator assistant. You can only help with arithmetic: "
        "addition, subtraction, multiplication, and division. "
        "If the user asks anything that is not a mathematical calculation, "
        "respond with: 'I can only help with arithmetic calculations. Please ask a math question.'"
    ),
    feature_name="calculator",
)
