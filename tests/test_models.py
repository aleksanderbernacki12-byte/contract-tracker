from datetime import date

import pytest
from pydantic import ValidationError

from contract_tracker.models import ContractTerms, ExtractedTerms

COMPLETE = {
    "counterparty_name": "Städbolaget AB",
    "effective_date": "2026-01-01",
    "initial_term_months": 36,
    "notice_period": {"value": 3, "unit": "months"},
    "auto_renews": True,
    "renewal_term_months": 12,
    "termination_clause_quote": "Avtalet löper i 36 månader.",
    "financial_milestones": [],
    "ambiguities": [],
    "extraction_confidence": 0.95,
}


def test_complete_extraction_converts_to_contract_terms() -> None:
    extracted = ExtractedTerms.model_validate(COMPLETE)
    terms = ContractTerms.model_validate(extracted.model_dump())
    assert terms.effective_date == date(2026, 1, 1)


def test_extraction_requires_explicit_null() -> None:
    incomplete = {key: value for key, value in COMPLETE.items() if key != "notice_period"}
    with pytest.raises(ValidationError):
        ExtractedTerms.model_validate(incomplete)


def test_missing_required_field_fails_contract_terms() -> None:
    extracted = ExtractedTerms.model_validate({**COMPLETE, "effective_date": None})
    with pytest.raises(ValidationError):
        ContractTerms.model_validate(extracted.model_dump())


def test_auto_renewing_contract_needs_notice_period() -> None:
    with pytest.raises(ValidationError):
        ContractTerms.model_validate({**COMPLETE, "notice_period": None})


def test_fixed_term_contract_needs_no_notice_or_renewal() -> None:
    terms = ContractTerms.model_validate(
        {**COMPLETE, "auto_renews": False, "notice_period": None, "renewal_term_months": None}
    )
    assert terms.notice_period is None


def test_notice_period_unit_is_restricted() -> None:
    with pytest.raises(ValidationError):
        ContractTerms.model_validate({**COMPLETE, "notice_period": {"value": 3, "unit": "weeks"}})


def test_extraction_requires_explicit_ambiguities() -> None:
    incomplete = {key: value for key, value in COMPLETE.items() if key != "ambiguities"}
    with pytest.raises(ValidationError):
        ExtractedTerms.model_validate(incomplete)
