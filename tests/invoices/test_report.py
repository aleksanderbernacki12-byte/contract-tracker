from contract_tracker.invoices.invoice_check import check
from contract_tracker.invoices.invoice_gate import Assessment
from contract_tracker.invoices.__main__ import render
from contract_tracker.invoices.price_models import InvoiceData
from tests.invoices.helpers import FEE_QUOTE, FakeIndex, contract_terms, invoice, invoice_line, price_terms


def report_for(bill: InvoiceData, notes: list[str] | None = None) -> str:
    result = check(price_terms(), contract_terms(), bill, FakeIndex({}), None)
    return render(Assessment(result, result.problems), bill, notes or [])


def assessment_for(amount: str) -> str:
    return report_for(invoice([invoice_line(amount)]))


def test_deviation_report_shows_amounts_and_clause() -> None:
    report = assessment_for("14900.00")
    assert report.splitlines()[1].startswith("AVVIKELSE")
    assert "Överdebitering 400,00 SEK" in report
    assert FEE_QUOTE in report


def test_clean_report_lists_each_line() -> None:
    report = assessment_for("14500.00")
    assert report.splitlines()[1].startswith("INGA AVVIKELSER")
    assert "tillåtet 14 500,00 SEK" in report


def test_review_report_lists_reasons() -> None:
    report = render(Assessment(None, ["fakturan anger ingen period"]), invoice([invoice_line("14500.00")]), [])
    assert report.splitlines()[1].startswith("GRANSKNING")
    assert "fakturan anger ingen period" in report


def test_notes_are_shown_in_review_and_clean_reports() -> None:
    bill = invoice([invoice_line("14500.00")])
    note = "Betalning sker inom 30 dagar"
    review_report = render(Assessment(None, ["fakturan anger ingen period"]), bill, [note])
    clean_report = report_for(bill, [note])
    for report in (review_report, clean_report):
        assert report.endswith(f"Anteckningar från avtalsläsningen:\n  - {note}")


def test_clean_report_flags_unmatched_line_with_its_amount() -> None:
    report = report_for(invoice([invoice_line("14500.00"), invoice_line("3000.00", contract_line=None)]))
    assert report.splitlines()[1] == (
        "INGA AVVIKELSER bland avtalade rader (1 rad(er) finns inte i avtalet, kontrollera)"
    )
    assert "3 000,00 SEK" in report


def test_review_report_starts_with_identity_line() -> None:
    report = render(Assessment(None, ["x"]), invoice([invoice_line("14500.00")]), [])
    assert report.splitlines()[0].startswith("Faktura 1001 från Städbolaget Glans AB")


def test_missing_supplier_name_falls_back_to_org_number() -> None:
    bill = invoice([invoice_line("14500.00")], supplier_name=None)
    first_line = report_for(bill).splitlines()[0]
    assert "559900-0001" in first_line
    assert "None" not in first_line


def test_identity_line_shows_line_count_and_sum() -> None:
    bill = invoice([invoice_line("14500.00"), invoice_line("3000.00", contract_line=None)])
    assert report_for(bill).splitlines()[0].endswith("2 rader, summa 17 500,00 SEK exkl. moms.")
