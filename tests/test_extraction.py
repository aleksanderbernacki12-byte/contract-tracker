import json
from datetime import date

import pytest

from contract_tracker.extraction import parse_claude_output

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
