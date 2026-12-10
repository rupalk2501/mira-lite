import json

from app.lambda_handler import handler


def api_gateway_event(method: str, path: str, body: str | None = None) -> dict:
    """A minimal API Gateway HTTP API (payload version 2.0) event."""
    return {
        "version": "2.0",
        "routeKey": "$default",
        "rawPath": path,
        "rawQueryString": "",
        "headers": {"content-type": "application/json", "host": "example.execute-api.local"},
        "requestContext": {
            "http": {
                "method": method,
                "path": path,
                "protocol": "HTTP/1.1",
                "sourceIp": "127.0.0.1",
                "userAgent": "pytest",
            },
            "stage": "$default",
        },
        "body": body,
        "isBase64Encoded": False,
    }


def test_health_through_the_lambda_handler():
    response = handler(api_gateway_event("GET", "/health"), None)
    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == {"status": "ok"}


def test_translate_without_key_returns_500_through_the_handler(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY_SSM_PARAM", raising=False)
    body = json.dumps({"text": "Hello", "target_language": "Finnish"})
    response = handler(api_gateway_event("POST", "/translate", body), None)
    assert response["statusCode"] == 500
