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
