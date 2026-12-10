def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_translate_returns_translation_and_metadata(client):
    response = client.post("/translate", json={"text": "Hello world", "target_language": "Finnish"})
    assert response.status_code == 200
    body = response.json()
    assert body["translation"] == "Hei maailma"
    assert body["model"] == "gpt-6-luna"
    assert body["latency_ms"] == 150
    assert body["usage"] == {"input_tokens": 12, "output_tokens": 5}
    assert body["request_id"]


def test_translate_passes_languages_to_the_provider(client, fake):
    client.post(
        "/translate",
        json={"text": "Hello", "target_language": "Swedish", "source_language": "English"},
    )
    assert fake.calls[0]["target_language"] == "Swedish"
    assert fake.calls[0]["source_language"] == "English"


def test_model_override_is_used(client, fake):
    client.post(
        "/translate",
        json={"text": "Hello", "target_language": "Finnish", "model": "gpt-6.1-terra"},
    )
    assert fake.calls[0]["model"] == "gpt-6.1-terra"


def test_default_model_comes_from_environment(client, fake, monkeypatch):
    monkeypatch.setenv("MIRA_MODEL", "my-test-model")
    client.post("/translate", json={"text": "Hello", "target_language": "Finnish"})
    assert fake.calls[0]["model"] == "my-test-model"


def test_empty_text_is_rejected(client):
    response = client.post("/translate", json={"text": "", "target_language": "Finnish"})
    assert response.status_code == 422


def test_blank_text_is_rejected(client):
    response = client.post("/translate", json={"text": "   ", "target_language": "Finnish"})
    assert response.status_code == 422


def test_missing_target_language_is_rejected(client):
    response = client.post("/translate", json={"text": "Hello"})
    assert response.status_code == 422


def test_text_over_the_limit_is_rejected(client, monkeypatch):
    monkeypatch.setenv("MIRA_MAX_INPUT_CHARS", "10")
    response = client.post("/translate", json={"text": "x" * 11, "target_language": "Finnish"})
    assert response.status_code == 422
    assert "longer than 10" in response.json()["detail"]


def test_provider_failure_returns_502(failing_client):
    response = failing_client.post(
        "/translate", json={"text": "Hello", "target_language": "Finnish"}
    )
    assert response.status_code == 502
    assert response.json()["detail"] == "translation provider failed"


def test_request_id_header_is_echoed(client):
    response = client.post(
        "/translate",
        json={"text": "Hello", "target_language": "Finnish"},
        headers={"x-request-id": "abc-123"},
    )
    assert response.headers["x-request-id"] == "abc-123"
    assert response.json()["request_id"] == "abc-123"


def test_token_is_required_when_configured(client, monkeypatch):
    monkeypatch.setenv("MIRA_API_TOKEN", "secret-token")
    body = {"text": "Hello", "target_language": "Finnish"}
    wrong = {"x-api-key": "wrong"}
    right = {"x-api-key": "secret-token"}
    assert client.post("/translate", json=body).status_code == 401
    assert client.post("/translate", json=body, headers=wrong).status_code == 401
    assert client.post("/translate", json=body, headers=right).status_code == 200


def test_health_does_not_need_a_token(client, monkeypatch):
    monkeypatch.setenv("MIRA_API_TOKEN", "secret-token")
    assert client.get("/health").status_code == 200
