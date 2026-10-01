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
    "notes": [],
    "extension_option": None,
    "open_ended": False,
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


FIXED_TERM_WITH_OPTION = {
    **COMPLETE,
    "auto_renews": False,
    "notice_period": None,
    "renewal_term_months": None,
    "extension_option": {"holder": "us", "extension_months": 12, "notice": {"value": 6, "unit": "months"}},
}


def test_fixed_term_contract_can_have_extension_option() -> None:
    terms = ContractTerms.model_validate(FIXED_TERM_WITH_OPTION)
    assert terms.extension_option is not None
    assert terms.extension_option.holder == "us"


def test_extension_option_needs_notice() -> None:
    option_without_notice = {"holder": "us", "extension_months": 12, "notice": None}
    with pytest.raises(ValidationError):
        ContractTerms.model_validate({**FIXED_TERM_WITH_OPTION, "extension_option": option_without_notice})


def test_auto_renewal_combined_with_extension_option_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ContractTerms.model_validate({**COMPLETE, "extension_option": FIXED_TERM_WITH_OPTION["extension_option"]})


def test_extraction_requires_explicit_extension_option() -> None:
    incomplete = {key: value for key, value in COMPLETE.items() if key != "extension_option"}
    with pytest.raises(ValidationError):
        ExtractedTerms.model_validate(incomplete)


OPEN_ENDED = {
    **COMPLETE,
    "open_ended": True,
    "initial_term_months": None,
    "auto_renews": False,
    "renewal_term_months": None,
}


def test_open_ended_contract_needs_no_initial_term() -> None:
    assert ContractTerms.model_validate(OPEN_ENDED).initial_term_months is None


def test_fixed_term_contract_needs_initial_term() -> None:
    with pytest.raises(ValidationError):
        ContractTerms.model_validate({**COMPLETE, "initial_term_months": None})


def test_open_ended_contract_cannot_auto_renew() -> None:
    with pytest.raises(ValidationError):
        ContractTerms.model_validate({**OPEN_ENDED, "auto_renews": True, "renewal_term_months": 12})


def test_open_ended_minimum_term_needs_notice() -> None:
    with pytest.raises(ValidationError):
        ContractTerms.model_validate({**OPEN_ENDED, "initial_term_months": 12, "notice_period": None})


def test_extraction_requires_explicit_open_ended() -> None:
    incomplete = {key: value for key, value in COMPLETE.items() if key != "open_ended"}
    with pytest.raises(ValidationError):
        ExtractedTerms.model_validate(incomplete)


def test_extraction_requires_explicit_notes() -> None:
    incomplete = {key: value for key, value in COMPLETE.items() if key != "notes"}
    with pytest.raises(ValidationError):
        ExtractedTerms.model_validate(incomplete)
