from datetime import date
from decimal import Decimal

from contract_tracker.invoices.invoice_check import check, money
from tests.invoices.helpers import (
    FakeIndex, contract_terms, indexation, invoice, invoice_line, price_line, price_terms,
)

NO_INDEX = FakeIndex({})
CONTRACT = contract_terms()


def test_correct_monthly_fee_is_within_the_contract() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14500.00")]), NO_INDEX, None)
    assert result.problems == []
    assert [finding.kind for finding in result.findings] == ["price_ok"]


def test_higher_monthly_fee_is_a_price_finding() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14900.00")]), NO_INDEX, None)
    [finding] = result.findings
    assert finding.kind == "price"
    assert finding.invoice_line == 0
    assert finding.allowed == Decimal("14500.00")
    assert finding.difference == Decimal("400.00")
    assert finding.quote == price_terms().price_lines[0].quote


def test_rounding_below_one_krona_is_not_a_finding() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14500.80")]), NO_INDEX, None)
    assert [finding.kind for finding in result.findings] == ["price_ok"]


def test_lower_price_is_not_a_finding() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14000.00")]), NO_INDEX, None)
    assert [finding.kind for finding in result.findings] == ["price_ok"]


def test_yearly_fee_is_scaled_to_a_quarterly_invoice() -> None:
    terms = price_terms([price_line(amount="168000.00", unit="year")])
    quarter = invoice([invoice_line("42000.00")], start=date(2026, 1, 1), end=date(2026, 3, 31))
    result = check(terms, CONTRACT, quarter, NO_INDEX, None)
    assert result.findings[0].kind == "price_ok"
    assert result.findings[0].allowed == Decimal("42000.00")


def test_hourly_line_compares_the_stated_total() -> None:
    terms = price_terms([price_line(), price_line(amount="450.00", unit="hour")])
    lines = [invoice_line("14500.00"), invoice_line("3120.00", contract_line=1, quantity="6", unit_price="520.00")]
    result = check(terms, CONTRACT, invoice(lines), NO_INDEX, None)
    finding = result.findings[1]
    assert finding.kind == "price"
    assert finding.difference == Decimal("420.00")


def test_hourly_total_that_differs_from_price_times_quantity_cannot_be_decided() -> None:
    terms = price_terms([price_line(amount="450.00", unit="hour")])
    result = check(terms, CONTRACT, invoice([invoice_line("3600.00", quantity="6", unit_price="450.00")]), NO_INDEX, None)
    assert any("unit price × quantity" in problem for problem in result.problems)
    assert all(finding.kind != "price" for finding in result.findings)


def test_hourly_line_without_unit_price_cannot_be_decided() -> None:
    terms = price_terms([price_line(amount="450.00", unit="hour")])
    result = check(terms, CONTRACT, invoice([invoice_line("3120.00")]), NO_INDEX, None)
    assert any("unit price" in problem for problem in result.problems)


def test_line_outside_the_contract_is_reported_not_accused() -> None:
    lines = [invoice_line("14500.00"), invoice_line("3200.00", contract_line=None)]
    result = check(price_terms(), CONTRACT, invoice(lines), NO_INDEX, None)
    assert [finding.kind for finding in result.findings] == ["price_ok", "unmatched_line"]
    assert result.problems == []


def test_uncertain_line_match_cannot_be_decided() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14500.00", certain=False)]), NO_INDEX, None)
    assert any("uncertain match" in problem for problem in result.problems)


def test_other_currency_cannot_be_decided() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("1200.00")], currency="EUR"), NO_INDEX, None)
    assert any("EUR" in problem for problem in result.problems)


def test_partial_month_cannot_be_decided() -> None:
    partial = invoice([invoice_line("7250.00")], start=date(2026, 3, 15), end=date(2026, 4, 14))
    result = check(price_terms(), CONTRACT, partial, NO_INDEX, None)
    assert any("partial period" in problem for problem in result.problems)


def test_period_spanning_an_adjustment_cannot_be_decided() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2026, 1, 1)))
    spanning = invoice([invoice_line("43500.00")], start=date(2025, 12, 1), end=date(2026, 2, 28))
    index = FakeIndex({(2024, 10): "400", (2025, 10): "410"})
    result = check(terms, CONTRACT, spanning, index, None)
    assert any("index adjustment" in problem for problem in result.problems)


def test_indexed_price_is_the_ceiling() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2026, 1, 1)))
    index = FakeIndex({(2024, 10): "400", (2025, 10): "410"})
    result = check(terms, CONTRACT, invoice([invoice_line("15225.00")]), index, None)
    [finding] = result.findings
    assert finding.allowed == Decimal("14862.50")
    assert finding.difference == Decimal("362.50")


def test_small_difference_on_an_indexed_line_goes_to_review() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2026, 1, 1)))
    index = FakeIndex({(2024, 10): "400", (2025, 10): "410"})
    # Allowed 14 862,50. Band = (14 862.5 × 0.0005 + 1) × 1 adjustment = 8,43, so 5 kr over is not an accusation.
    result = check(terms, CONTRACT, invoice([invoice_line("14867.50")]), index, None)
    assert any("rounded index change" in problem for problem in result.problems)


def test_first_adjustment_before_the_contract_start_cannot_be_decided() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2023, 1, 1)))
    index = FakeIndex({(2022, 10): "380", (2023, 10): "400", (2024, 10): "410", (2025, 10): "418.2"})
    result = check(terms, CONTRACT, invoice([invoice_line("14500.00")]), index, None)
    assert any("first adjustment" in problem for problem in result.problems)


def test_supplier_with_another_org_number_cannot_be_decided() -> None:
    other = invoice([invoice_line("14500.00")], supplier_org_number="556677-8899")
    assert any("supplier" in problem for problem in check(price_terms(), CONTRACT, other, NO_INDEX, None).problems)


def test_supplier_name_ignores_case_and_company_form() -> None:
    renamed = invoice([invoice_line("14500.00")], supplier_name="STÄDBOLAGET GLANS AKTIEBOLAG", supplier_org_number=None)
    assert check(price_terms(), CONTRACT, renamed, NO_INDEX, None).problems == []


def test_money_is_written_the_english_way() -> None:
    assert money(Decimal("4288.2"), "SEK") == "4,288.20 SEK"


def test_two_lines_on_the_same_fixed_fee_cannot_be_decided() -> None:
    lines = [invoice_line("14500.00"), invoice_line("14500.00")]
    result = check(price_terms(), CONTRACT, invoice(lines), NO_INDEX, None)
    assert any("several invoice lines" in problem for problem in result.problems)


def test_monthly_itemisation_of_a_quarter_cannot_be_decided() -> None:
    quarter = invoice([invoice_line("20000.00") for _ in range(3)], start=date(2026, 1, 1), end=date(2026, 3, 31))
    result = check(price_terms(), CONTRACT, quarter, NO_INDEX, None)
    assert any("several invoice lines" in problem for problem in result.problems)


def test_several_hourly_lines_on_one_rate_are_checked_one_by_one() -> None:
    terms = price_terms([price_line(amount="450.00", unit="hour")])
    lines = [invoice_line("2700.00", quantity="6", unit_price="450.00"),
             invoice_line("1800.00", quantity="4", unit_price="450.00")]
    result = check(terms, CONTRACT, invoice(lines), NO_INDEX, None)
    assert result.problems == []
    assert [finding.kind for finding in result.findings] == ["price_ok", "price_ok"]


def test_unit_price_times_quantity_must_match_the_line_total() -> None:
    terms = price_terms([price_line(amount="450.00", unit="hour")])
    misread = invoice([invoice_line("3120.00", quantity="7", unit_price="520.00")])
    assert any("unit price × quantity" in problem for problem in check(terms, CONTRACT, misread, NO_INDEX, None).problems)


def test_stated_quantity_on_a_fixed_fee_must_fit_the_period() -> None:
    three_months = invoice([invoice_line("43500.00", quantity="3", unit_price="14500.00")])
    result = check(price_terms(), CONTRACT, three_months, NO_INDEX, None)
    assert any("stated quantity" in problem for problem in result.problems)


def test_quantity_one_on_a_quarterly_share_of_a_yearly_fee_is_accepted() -> None:
    terms = price_terms([price_line(amount="168000.00", unit="year")])
    quarter = invoice([invoice_line("42000.00", quantity="1")], start=date(2026, 1, 1), end=date(2026, 3, 31))
    result = check(terms, CONTRACT, quarter, NO_INDEX, None)
    assert result.problems == []
    assert result.findings[0].kind == "price_ok"


def test_one_off_with_quantity_two_cannot_be_decided() -> None:
    terms = price_terms([price_line(amount="5000.00", unit="one_off")])
    two = invoice([invoice_line("10000.00", quantity="2", unit_price="5000.00")])
    assert any("stated quantity" in problem for problem in check(terms, CONTRACT, two, NO_INDEX, None).problems)


def test_uncertain_unmatched_line_goes_to_review() -> None:
    lines = [invoice_line("14500.00"), invoice_line("3200.00", contract_line=None, certain=False)]
    result = check(price_terms(), CONTRACT, invoice(lines), NO_INDEX, None)
    assert any("uncertain match" in problem for problem in result.problems)


def test_credit_line_cannot_be_decided() -> None:
    lines = [invoice_line("14500.00"), invoice_line("-14500.00", contract_line=None)]
    result = check(price_terms(), CONTRACT, invoice(lines), NO_INDEX, None)
    assert any("credit lines" in problem for problem in result.problems)


def test_difference_of_exactly_one_krona_is_within_tolerance() -> None:
    assert check(price_terms(), CONTRACT, invoice([invoice_line("14501.00")]), NO_INDEX, None).findings[0].kind == "price_ok"
    assert check(price_terms(), CONTRACT, invoice([invoice_line("14501.01")]), NO_INDEX, None).findings[0].kind == "price"


def test_overcharge_just_above_the_rounding_band_is_reported() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2026, 1, 1)))
    index = FakeIndex({(2024, 10): "400", (2025, 10): "410"})
    # Band 8,43; 14 871,00 − 14 862,50 = 8,50 is above it.
    result = check(terms, CONTRACT, invoice([invoice_line("14871.00")]), index, None)
    assert result.problems == []
    assert result.findings[0].kind == "price"


def test_supplier_matches_on_org_number_even_when_names_differ() -> None:
    renamed = invoice([invoice_line("14500.00")], supplier_name="Glans Städ & Fönster")
    assert check(price_terms(), CONTRACT, renamed, NO_INDEX, None).problems == []


def test_inconsistent_total_on_a_fixed_fee_cannot_be_decided() -> None:
    quarter = invoice([invoice_line("52000.00", quantity="3", unit_price="14500.00")], start=date(2026, 1, 1), end=date(2026, 3, 31))
    result = check(price_terms(), CONTRACT, quarter, NO_INDEX, None)
    assert any("unit price × quantity" in problem for problem in result.problems)
    assert not any(finding.kind == "price" for finding in result.findings)
