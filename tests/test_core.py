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


def test_messages_state_has_trace_id():
    from app.core.agent import MessagesState
    assert "trace_id" in MessagesState.__annotations__


def test_create_agent_tracing_no_op_when_langfuse_disabled():
    """Agent runs without error when get_langfuse() returns None."""
    from unittest.mock import patch, MagicMock
    from langchain_core.messages import HumanMessage, AIMessage
    from app.core.agent import create_agent

    fake_response = AIMessage(content="done", tool_calls=[])
    fake_response.usage_metadata = {"input_tokens": 10, "output_tokens": 5}

    with patch("app.core.agent.get_langfuse", return_value=None), \
         patch("app.core.model.load_model") as mock_load:
        mock_model = MagicMock()
        mock_model.bind_tools.return_value = mock_model
        mock_model.invoke.return_value = fake_response
        mock_load.return_value = mock_model

        agent = create_agent(tools=[], feature_name="test")
        result = agent.invoke({"messages": [HumanMessage(content="hello")]})

    assert result["trace_id"] == ""
    assert result["llm_calls"] == 1


def test_create_agent_calls_langfuse_trace_methods():
    """When Langfuse is enabled, trace/generation/update/flush are called."""
    from unittest.mock import patch, MagicMock
    from langchain_core.messages import HumanMessage, AIMessage
    from app.core.agent import create_agent

    fake_response = AIMessage(content="done", tool_calls=[])
    fake_response.usage_metadata = {"input_tokens": 10, "output_tokens": 5}

    mock_lf = MagicMock()
    mock_trace = MagicMock()
    mock_trace.id = "trace-abc"
    mock_lf.trace.return_value = mock_trace

    with patch("app.core.agent.get_langfuse", return_value=mock_lf), \
         patch("app.core.model.load_model") as mock_load:
        mock_model = MagicMock()
        mock_model.bind_tools.return_value = mock_model
        mock_model.invoke.return_value = fake_response
        mock_load.return_value = mock_model

        agent = create_agent(tools=[], feature_name="test-feature")
        result = agent.invoke({"messages": [HumanMessage(content="hello")]})

    assert result["trace_id"] == "trace-abc"
    mock_lf.trace.assert_called_once()
    call_kwargs = mock_lf.trace.call_args
    assert call_kwargs.kwargs.get("name") == "test-feature" or call_kwargs.args[0] == "test-feature"
    mock_trace.generation.assert_called_once()
    mock_trace.update.assert_called_once()
    mock_lf.flush.assert_called_once()
