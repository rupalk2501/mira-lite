import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    api_key: str
    model: str
    timeout_seconds: float
    max_input_chars: int


def load_settings() -> Settings:
    """Read settings from environment variables each time it is called."""
    return Settings(
        api_key=os.environ.get("OPENAI_API_KEY", ""),
        model=os.environ.get("MIRA_MODEL", "gpt-6-luna"),
        timeout_seconds=float(os.environ.get("MIRA_REQUEST_TIMEOUT", "20")),
        max_input_chars=int(os.environ.get("MIRA_MAX_INPUT_CHARS", "2000")),
    )
