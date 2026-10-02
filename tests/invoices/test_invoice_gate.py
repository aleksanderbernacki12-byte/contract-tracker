from datetime import date
from typing import Any

from contract_tracker.invoices.invoice_gate import assess
from contract_tracker.models import ExtractedTerms
from tests.invoices.helpers import FEE_QUOTE, FakeIndex, invoice, invoice_line, price_terms

TERM_QUOTE = "Avtalet gäller från den 1 januari 2024 i 36 månader och förlängs med 12 månader i taget."
CONTRACT_TEXT = f"§ 2 Avgift\n{FEE_QUOTE}\n\n§ 4 Avtalstid\n{TERM_QUOTE}"
NO_INDEX = FakeIndex({})


def extracted(**overrides: Any) -> ExtractedTerms:
    values: dict[str, Any] = {
        "counterparty_name": "Städbolaget Glans AB", "effective_date": "2024-01-01", "initial_term_months": 36,
        "notice_period": {"value": 3, "unit": "months"}, "auto_renews": True, "renewal_term_months": 12,
        "termination_clause_quote": TERM_QUOTE, "financial_milestones": [], "extension_option": None,
        "open_ended": False, "ambiguities": [], "notes": [], "extraction_confidence": 0.95,
    }
    return ExtractedTerms.model_validate({**values, **overrides})


def test_clean_invoice_is_ok() -> None:
    assessment = assess(extracted(), price_terms(), invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "ok"
    assert assessment.reasons == []


def test_overcharge_is_a_deviation() -> None:
    assessment = assess(extracted(), price_terms(), invoice([invoice_line("14900.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "deviation"


def test_unmatched_line_alone_is_still_ok() -> None:
    lines = [invoice_line("14500.00"), invoice_line("3200.00", contract_line=None)]
    assert assess(extracted(), price_terms(), invoice(lines), CONTRACT_TEXT, NO_INDEX, None).outcome == "ok"


def test_price_ambiguity_needs_review() -> None:
    unclear = price_terms(ambiguities=["§ 2 och Bilaga 1 anger olika månadsavgift."])
    assessment = assess(extracted(), unclear, invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("Bilaga 1" in reason for reason in assessment.reasons)


def test_price_quote_must_be_in_the_contract() -> None:
    invented = price_terms(lines=[price_terms().price_lines[0].model_copy(update={"quote": "Avgiften är 9 000 kr."})])
    assessment = assess(extracted(), invented, invoice([invoice_line("9000.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"


def test_low_invoice_confidence_needs_review() -> None:
    shaky = invoice([invoice_line("14500.00")], extraction_confidence=0.6)
    assert assess(extracted(), price_terms(), shaky, CONTRACT_TEXT, NO_INDEX, None).outcome == "review"


def test_invalid_deadline_terms_skip_the_check() -> None:
    assessment = assess(extracted(effective_date=None), price_terms(), invoice([invoice_line("14500.00")]),
                        CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert assessment.result is None


def test_contract_without_prices_needs_review() -> None:
    no_prices = price_terms(lines=[])
    assert assess(extracted(), no_prices, invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None).outcome == "review"


def test_implausible_start_date_needs_review() -> None:
    misread = extracted(effective_date="1925-01-01")
    assessment = assess(misread, price_terms(), invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("startdatum" in reason for reason in assessment.reasons)


def test_check_problems_become_reasons() -> None:
    other = invoice([invoice_line("14500.00")], supplier_org_number="556677-8899")
    assessment = assess(extracted(), price_terms(), other, CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("leverantören" in reason for reason in assessment.reasons)
