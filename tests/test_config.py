from app.config import load_settings


def test_defaults(monkeypatch):
    for name in ("OPENAI_API_KEY", "MIRA_MODEL", "MIRA_REQUEST_TIMEOUT", "MIRA_MAX_INPUT_CHARS"):
        monkeypatch.delenv(name, raising=False)
    settings = load_settings()
    assert settings.api_key == ""
    assert settings.model == "gpt-6-luna"
    assert settings.timeout_seconds == 20.0
    assert settings.max_input_chars == 2000


def test_environment_overrides_defaults(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "abc")
    monkeypatch.setenv("MIRA_MODEL", "other-model")
    monkeypatch.setenv("MIRA_REQUEST_TIMEOUT", "5")
    monkeypatch.setenv("MIRA_MAX_INPUT_CHARS", "100")
    settings = load_settings()
    assert settings.api_key == "abc"
    assert settings.model == "other-model"
    assert settings.timeout_seconds == 5.0
    assert settings.max_input_chars == 100
