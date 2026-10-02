from contract_tracker.invoices.invoice_check import check
from contract_tracker.invoices.invoice_gate import Assessment
from contract_tracker.invoices.__main__ import render
from tests.invoices.helpers import FEE_QUOTE, FakeIndex, contract_terms, invoice, invoice_line, price_terms


def assessment_for(amount: str) -> tuple[Assessment, str]:
    bill = invoice([invoice_line(amount)])
    result = check(price_terms(), contract_terms(), bill, FakeIndex({}), None)
    return Assessment(result, result.problems), render(Assessment(result, result.problems), bill, [])


def test_deviation_report_shows_amounts_and_clause() -> None:
    _, report = assessment_for("14900.00")
    assert report.startswith("AVVIKELSE")
    assert "Överdebitering 400,00 SEK" in report
    assert FEE_QUOTE in report


def test_clean_report_lists_each_line() -> None:
    _, report = assessment_for("14500.00")
    assert report.startswith("INGA AVVIKELSER")
    assert "tillåtet 14 500,00 SEK" in report


def test_review_report_lists_reasons() -> None:
    report = render(Assessment(None, ["fakturan anger ingen period"]), invoice([invoice_line("14500.00")]), [])
    assert report.startswith("GRANSKNING")
    assert "fakturan anger ingen period" in report


def test_notes_are_shown_in_review_and_clean_reports() -> None:
    bill = invoice([invoice_line("14500.00")])
    note = "Betalning sker inom 30 dagar"
    review_report = render(Assessment(None, ["fakturan anger ingen period"]), bill, [note])
    result = check(price_terms(), contract_terms(), bill, FakeIndex({}), None)
    clean_report = render(Assessment(result, result.problems), bill, [note])
    for report in (review_report, clean_report):
        assert report.endswith(f"Anteckningar från avtalsläsningen:\n  - {note}")
