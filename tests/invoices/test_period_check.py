from datetime import date
from decimal import Decimal

from contract_tracker.models import ExtensionOption, NoticePeriod
from contract_tracker.invoices.invoice_check import check
from tests.invoices.helpers import FakeIndex, contract_terms, invoice, invoice_line, price_terms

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
    assert any("avtalets slut" in problem for problem in result.problems)


def test_period_across_the_start_cannot_be_decided() -> None:
    across = invoice([invoice_line("29000.00")], start=date(2023, 12, 1), end=date(2024, 1, 31))
    result = check(price_terms(), contract_terms(), across, NO_INDEX, None)
    assert any("avtalets start" in problem for problem in result.problems)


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
    assert "fakturan anger ingen period" in result.problems
