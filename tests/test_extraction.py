import json
import subprocess
from datetime import date

import pytest
from pydantic import BaseModel

from contract_tracker.extraction import (
    ExtractionError,
    run_claude_cli,
    SenderContext,
    build_user_content,
    parse_claude_output,
    parse_structured_output,
)


class Tiny(BaseModel):
    answer: str


STRUCTURED = {
    "counterparty_name": "Städbolaget Glans AB",
    "effective_date": "2026-01-01",
    "initial_term_months": 36,
    "notice_period": {"value": 3, "unit": "months"},
    "auto_renews": True,
    "renewal_term_months": 12,
    "termination_clause_quote": "Detta avtal gäller från och med den 1 januari 2026",
    "financial_milestones": [],
    "ambiguities": [],
    "notes": [],
    "extension_option": None,
    "open_ended": False,
    "extraction_confidence": 0.9,
}


def test_structured_output_becomes_extracted_terms() -> None:
    stdout = json.dumps({"is_error": False, "result": "", "structured_output": STRUCTURED})
    extracted = parse_claude_output(stdout)
    assert extracted.effective_date == date(2026, 1, 1)


def test_cli_error_raises() -> None:
    stdout = json.dumps({"is_error": True, "result": "rate limited"})
    with pytest.raises(RuntimeError, match="rate limited"):
        parse_claude_output(stdout)


def test_user_content_carries_sender_and_contract() -> None:
    sender = SenderContext(address="anna@exempelgarden.se", name="Anna Svensson", signature="Mvh Anna\nExempelgården")
    content = build_user_content("§ 4 Avtalstid", sender)
    assert "anna@exempelgarden.se" in content
    assert "Anna Svensson" in content
    assert "Mvh Anna" in content
    assert content.index("Mvh Anna") < content.index("§ 4 Avtalstid")


def test_extraction_error_is_an_exception() -> None:
    assert issubclass(ExtractionError, Exception)


def test_structured_output_parses_into_any_schema() -> None:
    stdout = json.dumps({"is_error": False, "result": "", "structured_output": {"answer": "ja"}})
    assert parse_structured_output(stdout, Tiny) == Tiny(answer="ja")


def test_parse_structured_output_raises_decode_error_on_non_json() -> None:
    with pytest.raises(json.JSONDecodeError):
        parse_structured_output("not json", Tiny)


def test_run_claude_cli_turns_malformed_output_into_extraction_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class Completed:
        stdout = "not json"

    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: Completed())
    with pytest.raises(ExtractionError):
        run_claude_cli("system", "user", Tiny)
