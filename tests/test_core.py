def test_load_model_importable():
    from app.core.model import load_model
    assert callable(load_model)


def test_create_agent_importable():
    from app.core.agent import create_agent
    assert callable(create_agent)


def test_messages_state_importable():
    from app.core.agent import MessagesState
    assert MessagesState is not None


def test_create_agent_accepts_feature_name():
    from app.core.agent import create_agent
    agent = create_agent(tools=[], feature_name="test-feature")
    assert agent is not None


def test_create_agent_tracing_no_op_when_langfuse_disabled():
    """Agent runs without error and trace_id is empty when Langfuse is not configured."""
    from unittest.mock import patch, MagicMock
    from langchain_core.messages import HumanMessage, AIMessage
    from app.core.agent import create_agent

    fake_response = AIMessage(content="done", tool_calls=[])

    with patch("app.core.agent.create_callback_handler", return_value=None), \
         patch("app.core.model.load_model") as mock_load:
        mock_model = MagicMock()
        mock_model.bind_tools.return_value = mock_model
        mock_model.invoke.return_value = fake_response
        mock_load.return_value = mock_model

        agent = create_agent(tools=[], feature_name="test")
        result = agent.invoke({"messages": [HumanMessage(content="hello")]})

    assert result["trace_id"] == ""
    assert result["llm_calls"] == 1


def test_create_agent_injects_callback_handler_with_feature_name():
    """When Langfuse is enabled, the CallbackHandler is passed and trace_id is returned."""
    from unittest.mock import patch, MagicMock, call
    from langchain_core.messages import HumanMessage, AIMessage
    from app.core.agent import create_agent

    fake_response = AIMessage(content="done", tool_calls=[])

    mock_handler = MagicMock()
    mock_handler.last_trace_id = "trace-abc"

    with patch("app.core.agent.create_callback_handler", return_value=mock_handler), \
         patch("app.core.model.load_model") as mock_load:
        mock_model = MagicMock()
        mock_model.bind_tools.return_value = mock_model
        mock_model.invoke.return_value = fake_response
        mock_load.return_value = mock_model

        agent = create_agent(tools=[], feature_name="test-feature")
        result = agent.invoke({"messages": [HumanMessage(content="hello")]})

    assert result["trace_id"] == "trace-abc"
    assert result["llm_calls"] == 1
