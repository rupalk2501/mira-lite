import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    api_key: str
    api_token: str
    model: str
    timeout_seconds: float
    max_input_chars: int


@lru_cache(maxsize=None)
def _read_ssm_parameter(name: str) -> str:
    """Read one SecureString from AWS Parameter Store. Cached for the life of the Lambda."""
    import boto3  # already present in the Lambda runtime, only needed when SSM is used

    response = boto3.client("ssm").get_parameter(Name=name, WithDecryption=True)
    return response["Parameter"]["Value"]


def _secret(env_name: str, ssm_env_name: str) -> str:
    """Use the environment variable if set, otherwise the SSM parameter it points to."""
    value = os.environ.get(env_name, "")
    if value:
        return value
    parameter_name = os.environ.get(ssm_env_name, "")
    return _read_ssm_parameter(parameter_name) if parameter_name else ""


def load_settings() -> Settings:
    """Read settings from environment variables each time it is called."""
    return Settings(
        api_key=_secret("OPENAI_API_KEY", "OPENAI_API_KEY_SSM_PARAM"),
        api_token=_secret("MIRA_API_TOKEN", "MIRA_API_TOKEN_SSM_PARAM"),
        model=os.environ.get("MIRA_MODEL", "gpt-6-luna"),
        timeout_seconds=float(os.environ.get("MIRA_REQUEST_TIMEOUT", "20")),
        max_input_chars=int(os.environ.get("MIRA_MAX_INPUT_CHARS", "2000")),
    )
