import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import anthropic
import pytest
from pydantic import BaseModel

from contract_tracker.api_extraction import API_MODEL, run_claude_api
from contract_tracker.extraction import ExtractionError, run_claude_cli
from contract_tracker.usage_log import (
    UsageRecord,
    main,
    read_usage,
    record_from_cli_result,
    render,
    summarize,
    write_usage,
)


class Tiny(BaseModel):
    answer: str


CLI_RESULT = {
    "is_error": False,
    "result": "",
    "structured_output": {"answer": "ja"},
    "total_cost_usd": 0.0421,
    "duration_ms": 8123,
    "usage": {"input_tokens": 1200, "output_tokens": 300, "cache_read_input_tokens": 5000,
              "cache_creation_input_tokens": 0},
    "modelUsage": {"claude-opus-5-5": {}},
}


def fake_run(stdout: str = "", error: Exception | None = None) -> Any:
    def run(*args: Any, **kwargs: Any) -> Any:
        if error is not None:
            raise error
        return SimpleNamespace(stdout=stdout)
    return run


def test_cli_success_logs_cost_tokens_and_model(monkeypatch: pytest.MonkeyPatch, isolated_usage_log: Path) -> None:
    monkeypatch.setattr(subprocess, "run", fake_run(json.dumps(CLI_RESULT)))
    assert run_claude_cli("system", "user", Tiny) == Tiny(answer="ja")
    [record] = read_usage(isolated_usage_log)
    assert record.ok and record.harness == "cli" and record.schema == "Tiny"
    assert record.cost_usd == 0.0421
    assert (record.input_tokens, record.output_tokens, record.cache_read_input_tokens) == (1200, 300, 5000)
    assert record.duration_ms == 8123
    assert record.model == "claude-opus-5-5"


def test_cli_error_result_is_logged_as_failure_with_its_cost(
    monkeypatch: pytest.MonkeyPatch, isolated_usage_log: Path
) -> None:
    errored = {**CLI_RESULT, "is_error": True, "result": "rate limited"}
    monkeypatch.setattr(subprocess, "run", fake_run(json.dumps(errored)))
    with pytest.raises(ExtractionError):
        run_claude_cli("system", "user", Tiny)
    [record] = read_usage(isolated_usage_log)
    assert not record.ok and record.cost_usd == 0.0421
    assert record.error is not None and "rate limited" in record.error


def test_cli_process_failure_and_unreadable_output_are_logged(
    monkeypatch: pytest.MonkeyPatch, isolated_usage_log: Path
) -> None:
    monkeypatch.setattr(subprocess, "run", fake_run(error=subprocess.TimeoutExpired("claude", 600)))
    with pytest.raises(ExtractionError):
        run_claude_cli("system", "user", Tiny)
    monkeypatch.setattr(subprocess, "run", fake_run("not json"))
    with pytest.raises(ExtractionError):
        run_claude_cli("system", "user", Tiny)
    timeout, unreadable = read_usage(isolated_usage_log)
    assert not timeout.ok and timeout.error is not None and timeout.error.startswith("TimeoutExpired")
    assert not unreadable.ok and unreadable.cost_usd is None


def test_api_call_logs_tokens_without_inventing_a_price(isolated_usage_log: Path) -> None:
    usage = SimpleNamespace(input_tokens=900, output_tokens=250, cache_read_input_tokens=0,
                            cache_creation_input_tokens=0)
    response = SimpleNamespace(stop_reason="end_turn", parsed_output=Tiny(answer="ja"), usage=usage)
    client = cast(anthropic.Anthropic, SimpleNamespace(messages=SimpleNamespace(parse=lambda **_: response)))
    assert run_claude_api(client, "system", "user", Tiny) == Tiny(answer="ja")
    [record] = read_usage(isolated_usage_log)
    assert record.harness == "api" and record.model == API_MODEL and record.ok
    assert (record.input_tokens, record.output_tokens) == (900, 250)
    assert record.cost_usd is None


def test_refusal_is_logged_as_failure(isolated_usage_log: Path) -> None:
    response = SimpleNamespace(stop_reason="refusal", parsed_output=None, usage=None)
    client = cast(anthropic.Anthropic, SimpleNamespace(messages=SimpleNamespace(parse=lambda **_: response)))
    with pytest.raises(ExtractionError):
        run_claude_api(client, "system", "user", Tiny)
    [record] = read_usage(isolated_usage_log)
    assert not record.ok and record.error == "stop_reason=refusal"


def test_write_error_never_breaks_the_caller(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("x")
    write_usage(record_from_cli_result(CLI_RESULT, "Tiny", "opus", ok=True), blocker / "usage.jsonl")
    assert "could not write" in capsys.readouterr().err


def test_summary_groups_by_harness_and_schema() -> None:
    def rec(schema: str, cost: float | None, ok: bool = True) -> UsageRecord:
        return UsageRecord(timestamp="t", harness="cli", schema=schema, model="m", ok=ok, cost_usd=cost,
                           input_tokens=100, output_tokens=10, duration_ms=2000)
    summaries = summarize([rec("ExtractedTerms", 0.04), rec("ExtractedTerms", 0.06), rec("InvoiceData", None, ok=False)])
    terms, invoices = summaries
    assert (terms.key, terms.calls, terms.failures, terms.total_cost_usd) == ("cli/ExtractedTerms", 2, 0, 0.1)
    assert terms.median_cost_usd == pytest.approx(0.05)
    assert (invoices.calls, invoices.failures, invoices.total_cost_usd) == (1, 1, None)
    assert "cli/ExtractedTerms" in render(summaries)


def test_report_skips_bad_lines_and_handles_missing_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "usage.jsonl"
    assert main(["--path", str(path)]) == 0
    assert "No calls logged yet." in capsys.readouterr().out
    write_usage(record_from_cli_result(CLI_RESULT, "Tiny", "opus", ok=True), path)
    with path.open("a") as handle:
        handle.write("{broken\n")
    assert main(["--path", str(path)]) == 0
    captured = capsys.readouterr()
    assert "cli/Tiny" in captured.out and "skipping line 2" in captured.err
