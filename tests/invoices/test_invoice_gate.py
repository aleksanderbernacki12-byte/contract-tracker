from datetime import date
from typing import Any

import pytest

from contract_tracker.invoices.invoice_gate import assess
from contract_tracker.models import ExtractedTerms
from tests.invoices.helpers import FEE_QUOTE, FakeIndex, indexation, invoice, invoice_line, price_line, price_terms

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
    assert any("start date" in reason for reason in assessment.reasons)


def test_check_problems_become_reasons() -> None:
    other = invoice([invoice_line("14500.00")], supplier_org_number="556677-8899")
    assessment = assess(extracted(), price_terms(), other, CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("supplier" in reason for reason in assessment.reasons)


def test_invoice_without_compared_lines_needs_review() -> None:
    unmatched_only = invoice([invoice_line("99999.00", contract_line=None)])
    assessment = assess(extracted(), price_terms(), unmatched_only, CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("no invoice line" in reason for reason in assessment.reasons)


def test_empty_invoice_needs_review() -> None:
    assert assess(extracted(), price_terms(), invoice([]), CONTRACT_TEXT, NO_INDEX, None).outcome == "review"


def test_empty_quote_is_not_found() -> None:
    invented = price_terms(lines=[price_line(amount="9000.00", quote="")])
    assessment = assess(extracted(), invented, invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"


def test_amount_must_appear_in_its_quote() -> None:
    misread = price_terms(lines=[price_line(amount="1450.00")])
    assessment = assess(extracted(), misread, invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("the amount" in reason for reason in assessment.reasons)


def test_index_clause_in_the_text_without_extracted_indexation_needs_review() -> None:
    text = CONTRACT_TEXT + "\n\n§ 3 Prisjustering\nAvgiften justeras årligen med förändringen av KPI."
    assessment = assess(extracted(), price_terms(), invoice([invoice_line("14500.00")]), text, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("index" in reason for reason in assessment.reasons)


def test_invoice_date_far_from_the_period_needs_review() -> None:
    misread = invoice([invoice_line("14500.00")], start=date(2024, 3, 1), end=date(2024, 3, 31),
                      invoice_date=date(2026, 3, 5))
    assessment = assess(extracted(), price_terms(), misread, CONTRACT_TEXT, NO_INDEX, None)
    assert any("invoice date" in reason for reason in assessment.reasons)


def test_start_year_must_appear_in_the_contract() -> None:
    assessment = assess(extracted(effective_date="2021-01-01"), price_terms(), invoice([invoice_line("14500.00")]),
                        CONTRACT_TEXT, NO_INDEX, None)
    assert any("2021" in reason for reason in assessment.reasons)


def test_supplier_must_be_the_counterparty() -> None:
    own = price_terms(supplier_name="Fastighets AB Exempelgården", supplier_org_number=None)
    bill = invoice([invoice_line("14500.00")], supplier_name="Fastighets AB Exempelgården", supplier_org_number=None)
    assessment = assess(extracted(), own, bill, CONTRACT_TEXT, NO_INDEX, None)
    assert any("counterparty" in reason for reason in assessment.reasons)


def test_kpif_clause_without_extracted_indexation_needs_review() -> None:
    text = CONTRACT_TEXT + "\n\nPriset justeras årligen per 1 januari med förändringen i KPIF."
    assert assess(extracted(), price_terms(), invoice([invoice_line("14500.00")]), text, NO_INDEX, None).outcome == "review"


def test_fixed_yearly_increase_without_extracted_indexation_needs_review() -> None:
    text = CONTRACT_TEXT + "\n\nAvgiften höjs med 3 procent per år."
    assert assess(extracted(), price_terms(), invoice([invoice_line("14500.00")]), text, NO_INDEX, None).outcome == "review"


@pytest.mark.parametrize("clause", [
    "Priserna är fasta under hela avtalstiden och indexregleras inte.",
    "Avgiften omfattas inte av någon indexreglering.",
    "Någon prisjustering sker inte under avtalstiden.",
    "Avgiften är fast och ej indexreglerad.",
    "Prices are fixed and will not be indexed.",
    "The fee is not subject to CPI adjustment.",
    "No indexation applies to the fees.",
])
def test_explicitly_negated_index_clause_does_not_need_review(clause: str) -> None:
    text = CONTRACT_TEXT + f"\n\n§ 3 Pris\n{clause}"
    assessment = assess(extracted(), price_terms(), invoice([invoice_line("14500.00")]), text, NO_INDEX, None)
    assert assessment.reasons == []


@pytest.mark.parametrize("clause", [
    "Priserna indexregleras inte under det första avtalsåret, därefter justeras de med KPI.",
    "Priserna indexregleras inte under det första avtalsåret.",
    "Indexjustering görs inte oftare än en gång per år.",
    "Avgiften justeras enligt KPI men aldrig med mer än 3 procent.",
    "Avgiften får inte höjas med mer än KPI.",
    "Prices are not indexed until 1 January 2027.",
])
def test_qualified_or_partial_negation_still_needs_review(clause: str) -> None:
    text = CONTRACT_TEXT + f"\n\n§ 3 Pris\n{clause}"
    assessment = assess(extracted(), price_terms(), invoice([invoice_line("14500.00")]), text, NO_INDEX, None)
    assert any("index" in reason for reason in assessment.reasons)


def test_amount_with_non_breaking_space_is_found_in_its_quote() -> None:
    quote = "Avgiften är 14\u00a0500 kronor per månad exklusive moms."
    text = CONTRACT_TEXT.replace(FEE_QUOTE, quote)
    terms = price_terms(lines=[price_line(quote=quote)])
    assert assess(extracted(), terms, invoice([invoice_line("14500.00")]), text, NO_INDEX, None).outcome == "ok"


def test_yearly_fee_billed_in_arrears_is_not_flagged_by_the_invoice_date() -> None:
    yearly = price_terms(lines=[price_line(amount="174000.00", unit="year", quote="Årsavgiften är 174 000 kronor.")])
    text = CONTRACT_TEXT + "\n\nÅrsavgiften är 174 000 kronor."
    bill = invoice([invoice_line("174000.00")], start=date(2025, 1, 1), end=date(2025, 12, 31),
                   invoice_date=date(2026, 1, 15))
    assessment = assess(extracted(), yearly, bill, text, NO_INDEX, None)
    assert not any("invoice date" in reason for reason in assessment.reasons)


def test_short_table_cell_quote_is_accepted() -> None:
    text = CONTRACT_TEXT + "\n\nLokalvård | 14 500 kr"
    terms = price_terms(lines=[price_line(quote="14 500 kr")])
    assert assess(extracted(), terms, invoice([invoice_line("14500.00")]), text, NO_INDEX, None).outcome == "ok"


def test_first_adjustment_year_must_appear_in_the_contract() -> None:
    index_quote = "Avgiften justeras årligen med förändringen av KPI."
    text = CONTRACT_TEXT + f"\n\n{index_quote}"
    terms = price_terms(index=indexation(first_adjustment_date=date(2027, 1, 1), quote=index_quote))
    assessment = assess(extracted(), terms, invoice([invoice_line("14500.00")]), text, FakeIndex({}), None)
    assert any("first adjustment year 2027" in reason for reason in assessment.reasons)


def test_too_short_quote_gets_its_own_reason() -> None:
    terms = price_terms(lines=[price_line(quote="14 500")])
    reasons = assess(extracted(), terms, invoice([invoice_line("14500.00")]), CONTRACT_TEXT + " 14 500", NO_INDEX, None).reasons
    assert "the quote \"14 500\" is too short to verify" in reasons
    assert not any("not in the contract word for word" in reason for reason in reasons)


def test_quote_missing_from_the_contract_keeps_the_not_found_reason() -> None:
    terms = price_terms(lines=[price_line(quote="Avgiften är 14 500 kronor i månaden, ungefär.")])
    reasons = assess(extracted(), terms, invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None).reasons
    assert any("not in the contract word for word" in reason for reason in reasons)
