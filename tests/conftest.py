import pytest
from fastapi.testclient import TestClient

from app.llm import LLMResult, TranslationError
from app.main import app, get_translator


class FakeTranslator:
    """Stands in for the OpenAI client so tests never call the network."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls: list[dict] = []

    def translate(self, text, target_language, source_language, model):
        self.calls.append(
            {
                "text": text,
                "target_language": target_language,
                "source_language": source_language,
                "model": model,
            }
        )
        if self.fail:
            raise TranslationError("provider call failed: TimeoutError")
        return LLMResult(
            text="Hei maailma",
            model=model,
            input_tokens=12,
            output_tokens=5,
            latency_ms=150,
        )


@pytest.fixture
def fake():
    return FakeTranslator()


@pytest.fixture
def client(fake):
    app.dependency_overrides[get_translator] = lambda: fake
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def failing_client():
    app.dependency_overrides[get_translator] = lambda: FakeTranslator(fail=True)
    yield TestClient(app)
    app.dependency_overrides.clear()
