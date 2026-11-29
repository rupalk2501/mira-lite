from pydantic import BaseModel, Field


class TranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, description="Text to translate")
    target_language: str = Field(
        ..., min_length=2, max_length=40, description="For example: Finnish"
    )
    source_language: str | None = Field(
        default=None, max_length=40, description="Optional. The model detects it if left out"
    )
    model: str | None = Field(default=None, max_length=60, description="Optional model override")


class Usage(BaseModel):
    input_tokens: int
    output_tokens: int


class TranslateResponse(BaseModel):
    translation: str
    model: str
    latency_ms: int
    usage: Usage
    request_id: str
