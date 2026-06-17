import os

from langchain.chat_models import init_chat_model


def load_model():
    provider = os.getenv("MODEL_PROVIDER", "anthropic")
    model_name = os.getenv("MODEL_NAME", "claude-sonnet-4-6")
    extra = {}

    if provider == "lmstudio":
        provider = "openai"
        extra = {
            "base_url": os.getenv("LMSTUDIO_BASE_URL", "http://localhost:1234/v1"),
            "api_key": "lm-studio",
        }

    return init_chat_model(model_name, model_provider=provider, temperature=0, **extra)
