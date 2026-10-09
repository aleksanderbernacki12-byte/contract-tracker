from datetime import date
from typing import Any

from contract_tracker.models import ExtractedTerms
from contract_tracker.review_gate import extraction_problems, review, valid_terms

SOURCE = """§ 4 Avtalstid
Avtalet löper i 36 månader från
den 1 januari 2026 och förlängs därefter med 12 månader åt gången
om det inte sägs upp senast tre månader före avtalstidens utgång."""

QUOTE = (
    "Avtalet löper i 36 månader från den 1 januari 2026 och förlängs därefter med 12 månader "
    "åt gången om det inte sägs upp senast tre månader före avtalstidens utgång."
)

TODAY = date(2026, 6, 1)


def make_extracted(**overrides: Any) -> ExtractedTerms:
    fields: dict[str, Any] = {
        "counterparty_name": "Städbolaget AB",
        "effective_date": date(2026, 1, 1),
        "initial_term_months": 36,
        "notice_period": {"value": 3, "unit": "months"},
        "auto_renews": True,
        "renewal_term_months": 12,
        "termination_clause_quote": QUOTE,
        "financial_milestones": [],
        "ambiguities": [],
        "notes": [],
        "extension_option": None,
        "open_ended": False,
        "extraction_confidence": 0.95,
    }
    return ExtractedTerms.model_validate({**fields, **overrides})


def test_clean_extraction_passes() -> None:
    decision = review(make_extracted(), SOURCE, TODAY)
    assert not decision.needs_review
    assert decision.reasons == []


def test_missing_required_field_needs_review() -> None:
    decision = review(make_extracted(effective_date=None), SOURCE, TODAY)
    assert decision.needs_review
    assert any("effective_date" in reason for reason in decision.reasons)


def test_auto_renewal_without_notice_period_needs_review() -> None:
    decision = review(make_extracted(notice_period=None), SOURCE, TODAY)
    assert decision.needs_review


def test_quote_not_in_source_needs_review() -> None:
    decision = review(
        make_extracted(termination_clause_quote="Avtalet löper i 24 månader."), SOURCE, TODAY
    )
    assert decision.needs_review
    assert any("quote" in reason for reason in decision.reasons)


def test_blank_quote_needs_review() -> None:
    decision = review(make_extracted(termination_clause_quote=" \n"), SOURCE, TODAY)
    assert any("quote" in reason for reason in decision.reasons)


def test_quote_matches_despite_different_whitespace() -> None:
    decision = review(make_extracted(termination_clause_quote=f"  {QUOTE}\n"), SOURCE, TODAY)
    assert not decision.needs_review


def test_confidence_below_threshold_needs_review() -> None:
    decision = review(make_extracted(extraction_confidence=0.84), SOURCE, TODAY)
    assert decision.needs_review


def test_confidence_at_threshold_passes() -> None:
    decision = review(make_extracted(extraction_confidence=0.85), SOURCE, TODAY)
    assert not decision.needs_review


def test_passed_first_deadline_of_renewing_contract_rolls_forward() -> None:
    decision = review(make_extracted(), SOURCE, date(2028, 10, 1))
    assert not decision.needs_review


def test_passed_end_of_fixed_term_contract_needs_review() -> None:
    extracted = make_extracted(auto_renews=False, notice_period=None, renewal_term_months=None)
    decision = review(extracted, SOURCE, date(2029, 1, 1))
    assert decision.needs_review


def test_notice_not_shorter_than_term_needs_review() -> None:
    decision = review(make_extracted(notice_period={"value": 36, "unit": "months"}), SOURCE, TODAY)
    assert decision.needs_review


def test_effective_date_more_than_ten_years_ahead_needs_review() -> None:
    decision = review(make_extracted(effective_date=date(2036, 6, 2)), SOURCE, TODAY)
    assert decision.needs_review


def test_effective_date_more_than_ten_years_ago_needs_review() -> None:
    # Long term keeps the deadline in the future so only the age rule applies.
    extracted = make_extracted(effective_date=date(2016, 5, 31), initial_term_months=180)
    decision = review(extracted, SOURCE, TODAY)
    assert decision.needs_review


def test_all_failed_checks_are_reported() -> None:
    extracted = make_extracted(termination_clause_quote="Påhittad klausul.", extraction_confidence=0.5)
    decision = review(extracted, SOURCE, TODAY)
    assert len(decision.reasons) == 2


def test_reported_ambiguity_needs_review() -> None:
    ambiguity = "§ 5 anger 3 månaders uppsägning men Bilaga 2 anger 6 månader"
    decision = review(make_extracted(ambiguities=[ambiguity]), SOURCE, TODAY)
    assert decision.needs_review
    assert any(ambiguity in reason for reason in decision.reasons)


def test_passed_option_deadline_needs_review() -> None:
    extracted = make_extracted(
        auto_renews=False,
        notice_period=None,
        renewal_term_months=None,
        extension_option={"holder": "us", "extension_months": 12, "notice": {"value": 6, "unit": "months"}},
    )
    # Option deadline 2028-06-30 has passed but the contract only ends 2028-12-31.
    decision = review(extracted, SOURCE, date(2028, 8, 1))
    assert decision.needs_review



def test_open_ended_contract_without_deadline_passes() -> None:
    extracted = make_extracted(open_ended=True, initial_term_months=None, auto_renews=False, renewal_term_months=None)
    assert not review(extracted, SOURCE, TODAY).needs_review


def test_notes_do_not_trigger_review() -> None:
    extracted = make_extracted(notes=["Priserna är fasta de första 12 månaderna."])
    assert not review(extracted, SOURCE, TODAY).needs_review


def test_extraction_problems_ignore_passed_deadlines() -> None:
    expired = make_extracted(effective_date=date(2020, 1, 1), auto_renews=False, renewal_term_months=None,
                             notice_period=None)
    assert review(expired, SOURCE, TODAY).needs_review
    assert extraction_problems(expired, SOURCE) == []


def test_extraction_problems_report_invalid_terms() -> None:
    problems = extraction_problems(make_extracted(effective_date=None), SOURCE)
    assert any("effective_date" in problem for problem in problems)


def test_valid_terms_returns_none_for_invalid_terms() -> None:
    assert valid_terms(make_extracted(effective_date=None)) is None
    terms = valid_terms(make_extracted())
    assert terms is not None and terms.effective_date == date(2026, 1, 1)
