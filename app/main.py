import hmac
import json
import logging
import time
import uuid
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from app.config import Settings, load_settings
from app.llm import OpenAITranslator, TranslationError, Translator
from app.schemas import TranslateRequest, TranslateResponse, Usage

logger = logging.getLogger("mira")
logger.setLevel(logging.INFO)
logging.basicConfig(level=logging.INFO, format="%(message)s")


def log_event(event: str, **fields) -> None:
    """Write one JSON object per line, which CloudWatch and DataDog can parse."""
    logger.info(json.dumps({"event": event, **fields}))


app = FastAPI(title="mira-lite", version="0.1.0")

_translator: Translator | None = None


def get_settings() -> Settings:
    return load_settings()


def get_translator(settings: Annotated[Settings, Depends(get_settings)]) -> Translator:
    global _translator
    if _translator is None:
        if not settings.api_key:
            raise HTTPException(status_code=500, detail="OPENAI_API_KEY is not set")
        _translator = OpenAITranslator(settings.api_key, settings.timeout_seconds)
    return _translator


def require_token(
    settings: Annotated[Settings, Depends(get_settings)],
    x_api_key: Annotated[str | None, Header()] = None,
) -> None:
    """If MIRA_API_TOKEN is configured, /translate needs a matching x-api-key header."""
    if not settings.api_token:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.api_token):
        raise HTTPException(status_code=401, detail="missing or invalid x-api-key")


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request.state.request_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    response = await call_next(request)
    response.headers["x-request-id"] = request.state.request_id
    return response


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/translate", response_model=TranslateResponse, dependencies=[Depends(require_token)])
def translate(
    body: TranslateRequest,
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    translator: Annotated[Translator, Depends(get_translator)],
) -> TranslateResponse:
    request_id = request.state.request_id
    if len(body.text) > settings.max_input_chars:
        raise HTTPException(
            status_code=422,
            detail=f"text is longer than {settings.max_input_chars} characters",
        )
    if not body.text.strip():
        raise HTTPException(status_code=422, detail="text must not be blank")

    model = body.model or settings.model
    started = time.perf_counter()
    try:
        result = translator.translate(body.text, body.target_language, body.source_language, model)
    except TranslationError as exc:
        log_event("translate_failed", request_id=request_id, model=model, error=str(exc))
        raise HTTPException(status_code=502, detail="translation provider failed") from exc

    log_event(
        "translate_ok",
        request_id=request_id,
        model=result.model,
        target_language=body.target_language,
        input_chars=len(body.text),
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        latency_ms=result.latency_ms,
        total_ms=int((time.perf_counter() - started) * 1000),
    )
    return TranslateResponse(
        translation=result.text,
        model=result.model,
        latency_ms=result.latency_ms,
        usage=Usage(input_tokens=result.input_tokens, output_tokens=result.output_tokens),
        request_id=request_id,
    )


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log_event("unhandled_error", error=type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "internal error"})
