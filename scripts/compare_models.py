"""Compare OpenAI models on translation quality, latency and cost.

Run from the project root:

    python -m scripts.compare_models --dry-run     # no API calls, checks the wiring
    python -m scripts.compare_models               # real run, needs OPENAI_API_KEY

Quality is scored 1 to 5 by a judge model. Latency and token counts come from the
API responses. Cost is calculated from the token counts and the price table below.
"""

import argparse
import csv
import json
import os
import re
import statistics
import sys
from dataclasses import dataclass, fields
from datetime import date
from pathlib import Path

from openai import OpenAI

from app.llm import LLMResult, OpenAITranslator, TranslationError

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"

# USD per 1 million tokens (input, output). Taken from OpenAI's model pages in
# November 2026. Check the pricing page again before you reuse these numbers.
PRICES = {
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-6.2-sol": (2.00, 10.00),
    "gpt-6.2-astra": (8.00, 40.00),
}

DEFAULT_MODELS = "gpt-6-luna,gpt-6.1-terra,gpt-6.2-sol"
DEFAULT_JUDGE = "gpt-6.2-sol"

# Twenty English sentences, four for each of five target languages.
# They mix plain requests, numbers, technical wording, idioms and formal text.
SENTENCES = [
    (
        "Finnish",
        "The meeting has been moved to Thursday at 14:30, please confirm that you can attend.",
    ),
    (
        "Finnish",
        "I'm sorry, but the package you ordered is out of stock and will arrive two weeks late.",
    ),
    ("Finnish", "Could you tell me where the nearest train station is?"),
    (
        "Finnish",
        "The new payment system reduced failed transactions by 18 percent in the first month.",
    ),
    ("Swedish", "Please find the invoice attached; payment is due within 30 days."),
    ("Swedish", "It's raining cats and dogs, so we decided to stay at home."),
    ("Swedish", "Our service is currently unavailable due to scheduled maintenance."),
    (
        "Swedish",
        "She has worked as a software engineer for three years and enjoys solving difficult problems.",
    ),
    (
        "German",
        "We would be delighted to welcome you to our annual conference in Berlin next spring.",
    ),
    ("German", "The server returned an error because the request timed out after thirty seconds."),
    ("German", "Don't worry, it's not rocket science; you will get the hang of it quickly."),
    ("German", "Please keep your receipt, as it is required for any returns or exchanges."),
    ("French", "Thank you for your patience while we investigate the issue with your account."),
    (
        "French",
        "The restaurant is fully booked this weekend, but we have a table available on Monday evening.",
    ),
    ("French", "He missed the deadline by two days, which caused a delay in the whole project."),
    ("French", "To reset your password, click the link in the email we have just sent you."),
    (
        "Spanish",
        "The new employees will receive their access cards and laptops on their first day.",
    ),
    ("Spanish", "I would like to book a double room for three nights, starting on 12 March."),
    ("Spanish", "Break a leg at your interview tomorrow; I am sure it will go well."),
    ("Spanish", "Customer data must be stored securely and deleted when it is no longer needed."),
]

JUDGE_PROMPT = (
    "You are a strict bilingual reviewer. Score the translation from English to {language} "
    "from 1 to 5. 5 means accurate and natural. 4 means accurate with slightly unnatural "
    "wording. 3 means understandable but with a clear error. 2 means a serious meaning error. "
    "1 means wrong or unusable. Reply with JSON only, in this form: "
    '{{"score": 4, "issue": "short reason, or none"}}\n\n'
    "English: {source}\n{language}: {translation}"
)


@dataclass
class Row:
    model: str
    language: str
    source: str
    translation: str
    score: int | None
    issue: str
    latency_ms: int | None
    input_tokens: int
    output_tokens: int
    error: str


def parse_judge_reply(text: str) -> tuple[int | None, str]:
    """Pull the score and the reason out of the judge's reply."""
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        return None, "judge reply had no JSON"
    try:
        data = json.loads(match.group(0))
        score = int(data["score"])
    except (ValueError, KeyError, TypeError):
        return None, "judge reply could not be read"
    if not 1 <= score <= 5:
        return None, "judge score out of range"
    return score, str(data.get("issue", "")).strip()


def cost_usd(model: str, input_tokens: float, output_tokens: float) -> float | None:
    if model not in PRICES:
        return None
    price_in, price_out = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out) / 1_000_000


def summarise(rows: list[Row]) -> list[dict]:
    """One summary line per model, in the order the models first appear."""
    summaries = []
    for model in dict.fromkeys(r.model for r in rows):
        mine = [r for r in rows if r.model == model]
        ok = [r for r in mine if not r.error]
        scored = [r.score for r in ok if r.score is not None]
        latencies = [r.latency_ms for r in ok if r.latency_ms is not None]
        avg_in = statistics.mean(r.input_tokens for r in ok) if ok else 0
        avg_out = statistics.mean(r.output_tokens for r in ok) if ok else 0
        per_call = cost_usd(model, avg_in, avg_out)
        summaries.append(
            {
                "model": model,
                "calls": len(mine),
                "failures": len(mine) - len(ok),
                "avg_score": statistics.mean(scored) if scored else None,
                "median_latency_ms": statistics.median(latencies) if latencies else None,
                "max_latency_ms": max(latencies) if latencies else None,
                "avg_input_tokens": avg_in,
                "avg_output_tokens": avg_out,
                "cost_per_1000": per_call * 1000 if per_call is not None else None,
            }
        )
    return summaries


def _fmt(value, spec: str) -> str:
    return "n/a" if value is None else format(value, spec)


def markdown_table(summaries: list[dict]) -> str:
    lines = [
        "| Model | Avg quality (1-5) | Median latency (ms) | Slowest (ms) | "
        "Avg tokens in / out | Est. cost per 1,000 translations (USD) | Failed calls |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        lines.append(
            f"| {s['model']} | {_fmt(s['avg_score'], '.2f')} | "
            f"{_fmt(s['median_latency_ms'], '.0f')} | {_fmt(s['max_latency_ms'], '.0f')} | "
            f"{s['avg_input_tokens']:.0f} / {s['avg_output_tokens']:.0f} | "
            f"{_fmt(s['cost_per_1000'], '.3f')} | {s['failures']} of {s['calls']} |"
        )
    return "\n".join(lines)


class DryTranslator:
    """Stands in for the API so the script can be checked without spending money."""

    def translate(self, text, target_language, source_language, model):
        return LLMResult(f"[dry run] {text}", model, 40, 25, 100)


class Judge:
    def __init__(self, client, model: str) -> None:
        self.client = client
        self.model = model
        self.input_tokens = 0
        self.output_tokens = 0

    def score(self, language: str, source: str, translation: str) -> tuple[int | None, str]:
        prompt = JUDGE_PROMPT.format(language=language, source=source, translation=translation)
        try:
            response = self.client.chat.completions.create(
                model=self.model, messages=[{"role": "user", "content": prompt}]
            )
        except Exception as exc:
            return None, f"judge call failed: {type(exc).__name__}"
        usage = response.usage
        self.input_tokens += getattr(usage, "prompt_tokens", 0) or 0
        self.output_tokens += getattr(usage, "completion_tokens", 0) or 0
        content = response.choices[0].message.content if response.choices else ""
        return parse_judge_reply(content or "")


class DryJudge:
    model = "dry-run-judge"
    input_tokens = 0
    output_tokens = 0

    def score(self, language, source, translation):
        return 3, "dry run"


def run(models: list[str], translator, judge) -> list[Row]:
    rows = []
    for model in models:
        print(f"Running {model} ...", flush=True)
        for language, source in SENTENCES:
            try:
                result = translator.translate(source, language, "English", model)
            except TranslationError as exc:
                rows.append(Row(model, language, source, "", None, "", None, 0, 0, str(exc)))
                continue
            score, issue = judge.score(language, source, result.text)
            rows.append(
                Row(
                    model,
                    language,
                    source,
                    result.text,
                    score,
                    issue,
                    result.latency_ms,
                    result.input_tokens,
                    result.output_tokens,
                    "",
                )
            )
    return rows


def write_results(rows: list[Row], summaries: list[dict], judge_model: str, judge_cost, dry: bool):
    RESULTS_DIR.mkdir(exist_ok=True)
    stem = "model_comparison_dry_run" if dry else "model_comparison"
    with open(RESULTS_DIR / f"{stem}.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([f.name for f in fields(Row)])
        for row in rows:
            writer.writerow([getattr(row, f.name) for f in fields(Row)])

    judge_line = "n/a" if judge_cost is None else f"about ${judge_cost:.3f}"
    text = (
        f"# Model comparison ({date.today().isoformat()})\n\n"
        f"{len(SENTENCES)} English sentences, 4 each into Finnish, Swedish, German, French and "
        f"Spanish, sent once to each model. Quality is scored 1 to 5 by `{judge_model}` as judge. "
        f"Cost per 1,000 translations is calculated from the average token counts and the "
        f"price table in `scripts/compare_models.py`. Cost of the judge calls in this run: "
        f"{judge_line}.\n\n"
        f"{markdown_table(summaries)}\n\n"
        "## Limits of this test\n\n"
        "- Twenty sentences is a small sample, so small differences in the average score mean little.\n"
        "- A model is scoring other models' work. If the judge is also one of the models under "
        "test, it may favour its own style. Spot-check the CSV by hand.\n"
        "- Latency is one request per sentence from one laptop, not a load test.\n"
        "- Models that fail every call appear with `n/a`.\n"
    )
    (RESULTS_DIR / f"{stem}.md").write_text(text, encoding="utf-8")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--models", default=DEFAULT_MODELS, help="comma-separated model ids")
    parser.add_argument("--judge", default=DEFAULT_JUDGE, help="model that scores the translations")
    parser.add_argument("--dry-run", action="store_true", help="no API calls")
    args = parser.parse_args()
    models = [m.strip() for m in args.models.split(",") if m.strip()]

    if args.dry_run:
        translator, judge = DryTranslator(), DryJudge()
    else:
        key = os.environ.get("OPENAI_API_KEY", "")
        if not key:
            print("Set OPENAI_API_KEY in this terminal first.", file=sys.stderr)
            return 1
        translator = OpenAITranslator(key, timeout_seconds=60)
        judge = Judge(OpenAI(api_key=key, timeout=60, max_retries=2), args.judge)

    rows = run(models, translator, judge)
    summaries = summarise(rows)
    judge_cost = cost_usd(judge.model, judge.input_tokens, judge.output_tokens)
    text = write_results(rows, summaries, judge.model, judge_cost, args.dry_run)
    print()
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
