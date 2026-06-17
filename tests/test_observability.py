import os


def test_create_callback_handler_returns_none_without_env_vars():
    os.environ.pop("LANGFUSE_PUBLIC_KEY", None)
    os.environ.pop("LANGFUSE_SECRET_KEY", None)
    from app.core.observability import create_callback_handler
    assert create_callback_handler() is None


def test_create_callback_handler_is_importable():
    from app.core.observability import create_callback_handler
    assert callable(create_callback_handler)
