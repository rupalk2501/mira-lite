from scripts.compare_models import (
    SENTENCES,
    Row,
    cost_usd,
    markdown_table,
    parse_judge_reply,
    run,
    summarise,
)


def make_row(model="gpt-6-luna", score=4, latency=1000, error=""):
    return Row(model, "Finnish", "Hello", "Hei", score, "none", latency, 100, 50, error)


def test_parse_judge_reply_reads_plain_json():
    assert parse_judge_reply('{"score": 5, "issue": "none"}') == (5, "none")


def test_parse_judge_reply_reads_json_inside_text():
    score, issue = parse_judge_reply('Here you go:\n```json\n{"score": 3, "issue": "tense"}\n```')
    assert (score, issue) == (3, "tense")


def test_parse_judge_reply_rejects_bad_replies():
    assert parse_judge_reply("no json here")[0] is None
    assert parse_judge_reply('{"score": 9, "issue": "x"}')[0] is None
    assert parse_judge_reply('{"issue": "x"}')[0] is None


def test_cost_uses_the_price_table():
    # 1 million input tokens and 1 million output tokens on gpt-6-luna: 0.10 + 0.50
    assert cost_usd("gpt-6-luna", 1_000_000, 1_000_000) == 0.60


def test_cost_is_none_for_unknown_models():
    assert cost_usd("some-other-model", 100, 100) is None


def test_summarise_averages_and_counts_failures():
    rows = [
        make_row(score=4, latency=1000),
        make_row(score=2, latency=3000),
        make_row(error="provider call failed: TimeoutError", score=None, latency=None),
    ]
    summary = summarise(rows)[0]
    assert summary["calls"] == 3
    assert summary["failures"] == 1
    assert summary["avg_score"] == 3
    assert summary["median_latency_ms"] == 2000
    assert summary["max_latency_ms"] == 3000


def test_summarise_handles_a_model_that_always_fails():
    rows = [make_row(error="boom", score=None, latency=None)]
    summary = summarise(rows)[0]
    assert summary["avg_score"] is None
    assert "n/a" in markdown_table([summary])


def test_there_are_twenty_sentences_in_five_languages():
    assert len(SENTENCES) == 20
    assert len({language for language, _ in SENTENCES}) == 5


def test_run_covers_every_sentence_for_every_model():
    class Translator:
        def translate(self, text, target_language, source_language, model):
            from app.llm import LLMResult

            return LLMResult("x", model, 10, 5, 100)

    class Judge:
        def score(self, language, source, translation):
            return 4, "none"

    rows = run(["model-a", "model-b"], Translator(), Judge())
    assert len(rows) == 40
    assert {r.model for r in rows} == {"model-a", "model-b"}
