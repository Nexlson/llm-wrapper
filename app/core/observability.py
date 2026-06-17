import os
from langfuse import Langfuse

_client: Langfuse | None = None


def get_langfuse() -> Langfuse | None:
    global _client
    if _client is not None:
        return _client
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY")
    if not public_key or not secret_key:
        return None
    host = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")
    _client = Langfuse(public_key=public_key, secret_key=secret_key, host=host)
    return _client
