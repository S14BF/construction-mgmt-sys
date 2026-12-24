from app.routes import chatbot_routes
from conftest import register_owner


def test_unavailable_chatbot_model_is_loaded_once_without_breaking_app(
    app, monkeypatch
):
    client = app.test_client()
    headers, _user = register_owner(client)
    client.environ_base["HTTP_AUTHORIZATION"] = headers["Authorization"]
    calls = []

    def unavailable_model():
        calls.append(1)
        return None

    monkeypatch.setattr(chatbot_routes, "_load_attempted", False)
    monkeypatch.setattr(chatbot_routes, "_resources", None)
    monkeypatch.setattr(chatbot_routes, "_load_resources", unavailable_model)

    for _ in range(2):
        response = client.post("/api/v1/chat", json={"query": "How do I plan?"})
        assert response.status_code == 503
        assert response.json["error"] == "Chatbot model is unavailable"

    assert calls == [1]
    assert client.get("/api/v1/auth/me").status_code == 200
