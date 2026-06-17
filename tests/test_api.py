def test_health_endpoint():
    from app.api import app
    from starlette.testclient import TestClient

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_calculator_response_has_trace_id():
    from app.api import app
    from starlette.testclient import TestClient

    client = TestClient(app, raise_server_exceptions=False)
    # We only check shape, not a live LLM call, so mock the agent
    import unittest.mock as mock
    from langchain_core.messages import AIMessage

    fake_result = {
        "messages": [AIMessage(content="The answer is 5")],
        "llm_calls": 1,
        "trace_id": "test-trace-123",
    }
    with mock.patch("app.features.calculator.agent.invoke", return_value=fake_result):
        response = client.post("/calculator", json={"message": "what is 2+3"})

    assert response.status_code == 200
    body = response.json()
    assert "trace_id" in body
    assert body["trace_id"] == "test-trace-123"
