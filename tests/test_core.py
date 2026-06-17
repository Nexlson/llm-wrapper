def test_load_model_importable():
    from app.core.model import load_model
    assert callable(load_model)


def test_create_agent_importable():
    from app.core.agent import create_agent
    assert callable(create_agent)


def test_messages_state_importable():
    from app.core.agent import MessagesState
    assert MessagesState is not None
