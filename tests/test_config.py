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


def test_secret_is_read_from_ssm_when_env_var_is_missing(monkeypatch):
    from app import config

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY_SSM_PARAM", "/mira-lite/openai-api-key")
    monkeypatch.setattr(config, "_read_ssm_parameter", lambda name: f"value-of-{name}")
    assert config.load_settings().api_key == "value-of-/mira-lite/openai-api-key"


def test_env_var_wins_over_ssm(monkeypatch):
    from app import config

    monkeypatch.setenv("OPENAI_API_KEY", "from-env")
    monkeypatch.setenv("OPENAI_API_KEY_SSM_PARAM", "/mira-lite/openai-api-key")
    monkeypatch.setattr(config, "_read_ssm_parameter", lambda name: "from-ssm")
    assert config.load_settings().api_key == "from-env"
