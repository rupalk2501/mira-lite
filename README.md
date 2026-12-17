# mira-lite

[![CI](https://github.com/rupalk2501/mira-lite/actions/workflows/ci.yml/badge.svg)](https://github.com/rupalk2501/mira-lite/actions/workflows/ci.yml)

A small multilingual translation API. A client sends text and a target language, and gets the translation back along with the model used, the latency and the token counts. It is a FastAPI service that calls the OpenAI API, deployed on AWS Lambda behind API Gateway with Terraform.

I built it to practise the full path from code to a running cloud service: a tested API, infrastructure as code, a CI pipeline, and acceptance tests that run against the live deployment.

## Architecture

```mermaid
flowchart LR
    Client["Client"] -->|"HTTPS + x-api-key"| APIGW["API Gateway (HTTP API)"]
    APIGW --> Lambda["Lambda: FastAPI via Mangum"]
    Lambda -->|"read at cold start"| SSM["SSM Parameter Store (SecureString)"]
    Lambda -->|"chat completions"| OpenAI["OpenAI API"]
    Lambda --> Logs["CloudWatch Logs"]
```

- API Gateway forwards every request to one Lambda function. Throttling is set to a burst of 5 and a steady rate of 2 requests per second.
- The function runs the FastAPI app through Mangum, the adapter that turns API Gateway events into ASGI requests.
- The OpenAI key and the API token live in SSM Parameter Store as SecureStrings. The function reads them on cold start and keeps them in memory. I created both by hand, so neither value is in the Terraform code or the Terraform state.
- Each translation writes one JSON log line with a request id, model, target language, token counts and latency.
- Everything is in `eu-north-1`.

## API

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | none | Returns 200 when the service is up |
| POST | `/translate` | `x-api-key` header | Translates text |

Request body for `/translate`:

| Field | Required | Notes |
|---|---|---|
| `text` | yes | Up to 2,000 characters by default. Blank text is rejected with 422. |
| `target_language` | yes | For example `Finnish` |
| `source_language` | no | The model detects it if you leave it out |
| `model` | no | Overrides the default model for one request |

Example:

```bash
curl -X POST "$API_URL/translate" \
  -H "x-api-key: $MIRA_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"text": "Good morning, how are you?", "target_language": "Finnish"}'
```

Example response (values will differ):

```json
{
  "translation": "Hyvää huomenta, mitä kuuluu?",
  "model": "gpt-6-luna",
  "latency_ms": 1900,
  "usage": { "input_tokens": 60, "output_tokens": 33 },
  "request_id": "..."
}
```

Status codes: 401 for a missing or wrong token, 422 for invalid input, 502 when the model call fails, 500 for anything unexpected.

## Run it locally

You need Python 3.12 and an OpenAI API key.

```bash
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
export OPENAI_API_KEY="your-key"  # on PowerShell: $env:OPENAI_API_KEY = "your-key"
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the interactive API page. With Docker, `docker compose up --build` does the same thing and reads `OPENAI_API_KEY` from your shell.

Settings, all read from environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | none | OpenAI key. On Lambda it is read from SSM instead. |
| `MIRA_API_TOKEN` | none | If set, `/translate` requires it in the `x-api-key` header |
| `MIRA_MODEL` | `gpt-6-luna` | Default model |
| `MIRA_REQUEST_TIMEOUT` | `20` | Seconds to wait for OpenAI |
| `MIRA_MAX_INPUT_CHARS` | `2000` | Longest accepted text |

## Tests

```bash
ruff check .
ruff format --check .
pytest
```

- **33 unit tests** run without any network access. A fake translator stands in for OpenAI, and the Lambda handler is tested with API Gateway events.
- **5 Robot Framework acceptance tests** in `acceptance/` call the deployed API: the health check, a missing token, a wrong token, a blank text, and one real translation checked for its fields. They need the live address and the token:

```bash
export MIRA_BASE_URL="https://your-api-id.execute-api.eu-north-1.amazonaws.com"
export MIRA_API_TOKEN="your-token"
robot --outputdir acceptance/output acceptance/api.robot
```

The tests switch off Robot's logging while they handle the token, so it does not end up in `log.html`.

## CI

GitHub Actions runs on every push and pull request:

- ruff lint and format check, then the unit tests
- `terraform fmt -check`, `terraform init -backend=false` and `terraform validate`
- a Docker image build

The acceptance tests are not part of the pipeline, because they need a real token and a live deployment. I run them by hand after a deploy.

## Deploy

Requires an AWS account with credentials configured, Terraform and Python 3.12.

```bash
# 1. Build the Lambda package (Linux wheels, so it works from Windows too)
python scripts/build_lambda.py

# 2. Store the two secrets once (use your own values)
aws ssm put-parameter --name /mira-lite/openai-api-key --type SecureString --value "..."
aws ssm put-parameter --name /mira-lite/api-token --type SecureString --value "..."

# 3. Create the infrastructure
cd terraform
terraform init
terraform apply
```

`terraform apply` prints the API address as `api_url`. To remove everything, run `terraform destroy` and delete the two parameters.

## Model comparison

`scripts/compare_models.py` sends 20 English sentences (4 each into Finnish, Swedish, German, French and Spanish) to three models. A fourth call asks `gpt-6.2-sol` to score each translation from 1 to 5. The run on 2026-12-17 gave this:

| Model | Avg quality | Median latency | Est. cost per 1,000 translations |
|---|---|---|---|
| gpt-6-luna | 4.85 | 1,384 ms | $0.04 |
| gpt-6.1-terra | 4.85 | 2,810 ms | $0.23 |
| gpt-6.2-sol | 4.85 | 1,558 ms | $0.38 |

All three scored the same, with 17 fives and 3 fours each, and none