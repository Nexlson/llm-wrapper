import os


def create_callback_handler():
    """Returns a Langfuse CallbackHandler if credentials are configured, else None."""
    if not os.getenv("LANGFUSE_PUBLIC_KEY") or not os.getenv("LANGFUSE_SECRET_KEY"):
        return None
    from langfuse.langchain import CallbackHandler
    return CallbackHandler()
