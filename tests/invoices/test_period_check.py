from datetime import date
from decimal import Decimal

from contract_tracker.models import ExtensionOption, NoticePeriod
from contract_tracker.invoices.invoice_check import check
from tests.invoices.helpers import FakeIndex, contract_terms, invoice, invoice_line, price_line, price_terms

NO_INDEX = FakeIndex({})
FIXED_TERM = contract_terms(effective_date=date(2025, 9, 1), initial_term_months=12, auto_renews=False,
                            renewal_term_months=None, notice_period=None)


def test_invoice_before_the_start_is_a_period_finding() -> None:
    early = invoice([invoice_line("14500.00")], start=date(2023, 12, 1), end=date(2023, 12, 31))
    [finding] = check(price_terms(), contract_terms(), early, NO_INDEX, None).findings
    assert finding.kind == "period"
    assert finding.difference == Decimal("14500.00")


def test_invoice_after_a_fixed_term_is_a_period_finding() -> None:
    late = invoice([invoice_line("14500.00")], start=date(2026, 9, 1), end=date(2026, 9, 30))
    [finding] = check(price_terms(), FIXED_TERM, late, NO_INDEX, None).findings
    assert finding.kind == "period"
    assert "2026-08-31" in finding.explanation
    assert finding.difference == Decimal("14500.00")


def test_invoice_after_termination_is_a_period_finding() -> None:
    after = invoice([invoice_line("14500.00")], start=date(2026, 1, 1), end=date(2026, 1, 31))
    [finding] = check(price_terms(), contract_terms(), after, NO_INDEX, date(2025, 12, 31)).findings
    assert finding.kind == "period"


def test_auto_renewing_contract_without_termination_has_no_end() -> None:
    later = invoice([invoice_line("14500.00")], start=date(2030, 1, 1), end=date(2030, 1, 31))
    assert [f.kind for f in check(price_terms(), contract_terms(), later, NO_INDEX, None).findings] == ["price_ok"]


def test_period_across_the_end_cannot_be_decided() -> None:
    across = invoice([invoice_line("43500.00")], start=date(2026, 8, 1), end=date(2026, 10, 31))
    result = check(price_terms(), FIXED_TERM, across, NO_INDEX, None)
    assert any("end of the contract" in problem for problem in result.problems)
    assert result.findings == []


def test_period_across_the_start_cannot_be_decided() -> None:
    across = invoice([invoice_line("29000.00")], start=date(2023, 12, 1), end=date(2024, 1, 31))
    result = check(price_terms(), contract_terms(), across, NO_INDEX, None)
    assert any("contract start" in problem for problem in result.problems)
    assert result.findings == []


def test_extension_option_may_have_extended_the_contract() -> None:
    with_option = FIXED_TERM.model_copy(update={
        "extension_option": ExtensionOption(holder="us", extension_months=12,
                                            notice=NoticePeriod(value=3, unit="months")),
    })
    late = invoice([invoice_line("14500.00")], start=date(2026, 9, 1), end=date(2026, 9, 30))
    result = check(price_terms(), with_option, late, NO_INDEX, None)
    assert any("option" in problem for problem in result.problems)


def test_invoice_without_period_cannot_be_decided() -> None:
    result = check(price_terms(), contract_terms(), invoice([invoice_line("14500.00")], start=None, end=None), NO_INDEX, None)
    assert "the invoice states no period" in result.problems


def test_reversed_period_cannot_be_decided() -> None:
    reversed_period = invoice([invoice_line("14500.00")], start=date(2026, 9, 30), end=date(2026, 9, 1))
    assert any("ends before" in p for p in check(price_terms(), FIXED_TERM, reversed_period, NO_INDEX, None).problems)


def test_credit_line_after_the_end_cannot_be_decided() -> None:
    late = invoice([invoice_line("-3000.00", contract_line=None)], start=date(2026, 9, 1), end=date(2026, 9, 30))
    result = check(price_terms(), FIXED_TERM, late, NO_INDEX, None)
    assert any("credit lines" in p for p in result.problems)
    assert not any(f.kind == "period" for f in result.findings)


def test_unmatched_line_after_the_end_is_not_counted() -> None:
    lines = [invoice_line("14500.00"), invoice_line("900.00", contract_line=None)]
    late = invoice(lines, start=date(2026, 9, 1), end=date(2026, 9, 30))
    result = check(price_terms(), FIXED_TERM, late, NO_INDEX, None)
    [period] = [f for f in result.findings if f.kind == "period"]
    assert period.difference == Decimal("14500.00")
    assert "unmatched_line" in [f.kind for f in result.findings]
    assert result.problems == []


def test_uncertain_line_after_the_end_cannot_be_decided() -> None:
    late = invoice([invoice_line("900.00", certain=False)], start=date(2026, 9, 1), end=date(2026, 9, 30))
    assert any("uncertain match" in p for p in check(price_terms(), FIXED_TERM, late, NO_INDEX, None).problems)


def test_other_currency_after_the_end_cannot_be_decided() -> None:
    late = invoice([invoice_line("1200.00")], start=date(2026, 9, 1), end=date(2026, 9, 30), currency="EUR")
    assert any("EUR" in p for p in check(price_terms(), FIXED_TERM, late, NO_INDEX, None).problems)


def test_invoice_without_lines_after_the_end_cannot_be_decided() -> None:
    late = invoice([], start=date(2026, 9, 1), end=date(2026, 9, 30))
    result = check(price_terms(), FIXED_TERM, late, NO_INDEX, None)
    assert any("no contracted amounts" in p for p in result.problems)
    assert not any(f.kind == "period" for f in result.findings)


def test_single_day_on_a_fixed_fee_after_the_end_cannot_be_decided() -> None:
    late = invoice([invoice_line("14500.00")], start=date(2026, 9, 15), end=date(2026, 9, 15))
    assert any("partial period" in p for p in check(price_terms(), FIXED_TERM, late, NO_INDEX, None).problems)


def test_termination_before_the_start_cannot_be_decided() -> None:
    after = invoice([invoice_line("14500.00")], start=date(2026, 1, 1), end=date(2026, 1, 31))
    result = check(price_terms(), contract_terms(), after, NO_INDEX, date(2023, 12, 31))
    assert any("termination date" in p for p in result.problems)


def test_terminated_per_is_the_last_contract_day() -> None:
    last = invoice([invoice_line("14500.00")], start=date(2025, 12, 1), end=date(2025, 12, 31))
    result = check(price_terms(), contract_terms(), last, NO_INDEX, date(2025, 12, 31))
    assert [f.kind for f in result.findings] == ["price_ok"]


def test_period_across_termination_cannot_be_decided() -> None:
    across = invoice([invoice_line("43500.00")], start=date(2025, 11, 1), end=date(2026, 1, 31))
    result = check(price_terms(), contract_terms(), across, NO_INDEX, date(2025, 12, 31))
    assert any("end of the contract" in p for p in result.problems)
    assert result.findings == []


def test_last_month_of_a_fixed_term_is_within_the_contract() -> None:
    last = invoice([invoice_line("14500.00")], start=date(2026, 8, 1), end=date(2026, 8, 31))
    assert [f.kind for f in check(price_terms(), FIXED_TERM, last, NO_INDEX, None).findings] == ["price_ok"]


def test_open_ended_contract_with_a_minimum_term_has_no_end() -> None:
    open_ended = contract_terms(open_ended=True, auto_renews=False, renewal_term_months=None, initial_term_months=12)
    later = invoice([invoice_line("14500.00")], start=date(2030, 1, 1), end=date(2030, 1, 31))
    assert [f.kind for f in check(price_terms(), open_ended, later, NO_INDEX, None).findings] == ["price_ok"]


def test_earlier_problems_are_kept_next_to_a_period_finding() -> None:
    late = invoice([invoice_line("14500.00")], start=date(2026, 9, 1), end=date(2026, 9, 30),
                   supplier_org_number="556677-8899")
    result = check(price_terms(), FIXED_TERM, late, NO_INDEX, None)
    assert any(f.kind == "period" for f in result.findings)
    assert any("supplier" in p and "556677-8899" in p for p in result.problems)


def test_outside_the_period_the_unit_price_times_quantity_must_match_the_total() -> None:
    hourly = price_terms([price_line("1200.00", unit="hour", quote="Timpriset är 1 200 kronor per timme exklusive moms.")])
    misread = invoice([invoice_line("120000.00", quantity="10", unit_price="1200.00")],
                      start=date(2026, 4, 1), end=date(2026, 4, 30))
    result = check(hourly, contract_terms(), misread, NO_INDEX, date(2026, 3, 31))
    assert any("unit price × quantity" in problem for problem in result.problems)
