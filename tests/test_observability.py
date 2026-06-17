import os


def test_get_langfuse_returns_none_without_env_vars():
    os.environ.pop("LANGFUSE_PUBLIC_KEY", None)
    os.environ.pop("LANGFUSE_SECRET_KEY", None)
    import app.core.observability as obs_module
    obs_module._client = None  # reset singleton in case a prior test cached it
    assert obs_module.get_langfuse() is None


def test_get_langfuse_is_importable():
    from app.core.observability import get_langfuse
    assert callable(get_langfuse)
