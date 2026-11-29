import time
from dataclasses import dataclass
from typing import Protocol

from openai import OpenAI


class TranslationError(Exception):
    """Raised when the LLM provider fails or returns nothing usable."""


@dataclass
class LLMResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_ms: int


class Translator(Protocol):
    def translate(
        self, text: str, target_language: str, source_language: str | None, model: str
    ) -> LLMResult: ...


SYSTEM_PROMPT = (
    "You are a professional translator. Translate the user's text into the requested "
    "language. Keep the meaning, tone and formatting. Return only the translation, "
    "with no notes or quotation marks."
)


class OpenAITranslator:
    def __init__(self, api_key: str, timeout_seconds: float = 20.0) -> None:
        # max_retries=2 lets the SDK retry on timeouts, 429 and 5xx with backoff
        self._client = OpenAI(api_key=api_key, timeout=timeout_seconds, max_retries=2)

    def translate(
        self, text: str, target_language: str, source_language: str | None, model: str
    ) -> LLMResult:
        source = source_language or "the detected language"
        user_prompt = f"Translate from {source} to {target_language}:\n\n{text}"
        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )
        except Exception as exc:  # the SDK raises several error types
            raise TranslationError(f"provider call failed: {type(exc).__name__}") from exc
        latency_ms = int((time.perf_counter() - started) * 1000)

        content = response.choices[0].message.content if response.choices else None
        if not content or not content.strip():
            raise TranslationError("provider returned an empty answer")

        usage = response.usage
        return LLMResult(
            text=content.strip(),
            model=response.model or model,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
            latency_ms=latency_ms,
        )
