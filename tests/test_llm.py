from types import SimpleNamespace

import pytest

from app.llm import OpenAITranslator, TranslationError


def make_response(content, model="gpt-6-luna", prompt_tokens=20, completion_tokens=8):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        model=model,
        usage=SimpleNamespace(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
    )


class FakeCompletions:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        return self.response


def translator_with(completions):
    translator = OpenAITranslator(api_key="test-key")
    translator._client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return translator


def test_translate_maps_the_provider_response():
    completions = FakeCompletions(response=make_response("  Hei maailma  "))
    result = translator_with(completions).translate("Hello world", "Finnish", None, "gpt-6-luna")
    assert result.text == "Hei maailma"
    assert result.input_tokens == 20
    assert result.output_tokens == 8
    assert result.latency_ms >= 0


def test_prompt_contains_text_and_target_language():
    completions = FakeCompletions(response=make_response("Hej"))
    translator_with(completions).translate("Hello", "Swedish", "English", "gpt-6-luna")
    messages = completions.kwargs["messages"]
    assert messages[0]["role"] == "system"
    assert "Hello" in messages[1]["content"]
    assert "Swedish" in messages[1]["content"]
    assert "English" in messages[1]["content"]
    assert completions.kwargs["model"] == "gpt-6-luna"


def test_provider_exception_becomes_translation_error():
    completions = FakeCompletions(error=TimeoutError("slow"))
    with pytest.raises(TranslationError, match="TimeoutError"):
        translator_with(completions).translate("Hello", "Finnish", None, "gpt-6-luna")


def test_empty_answer_becomes_translation_error():
    completions = FakeCompletions(response=make_response("   "))
    with pytest.raises(TranslationError, match="empty"):
        translator_with(completions).translate("Hello", "Finnish", None, "gpt-6-luna")


def test_missing_usage_defaults_to_zero_tokens():
    response = make_response("Hei")
    response.usage = None
    result = translator_with(FakeCompletions(response=response)).translate(
        "Hello", "Finnish", None, "gpt-6-luna"
    )
    assert result.input_tokens == 0
    assert result.output_tokens == 0
