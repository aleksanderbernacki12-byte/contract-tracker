import argparse
import sys
from datetime import date
from pathlib import Path

from contract_tracker.extraction import ClaudeCliExtractor, ExtractionError, SenderContext, read_contract_text
from contract_tracker.invoices.index_source import LocalIndexTable
from contract_tracker.invoices.invoice_extraction import InvoiceExtractor
from contract_tracker.invoices.invoice_gate import Assessment, assess
from contract_tracker.invoices.price_extraction import PriceExtractor
from contract_tracker.invoices.price_models import InvoiceData

EXIT_CODES = {"ok": 0, "deviation": 1, "review": 2}
EXTRACTION_FAILED = 3


def render(assessment: Assessment, invoice: InvoiceData, notes: list[str]) -> str:
    if assessment.outcome == "review":
        lines = ["GRANSKNING: underlaget räcker inte för ett säkert besked.",
                 *(f"  - {reason}" for reason in assessment.reasons)]
    else:
        assert assessment.result is not None
        header = "AVVIKELSE" if assessment.outcome == "deviation" else "INGA AVVIKELSER"
        lines = [
            f"{header}: faktura {invoice.invoice_number or '(utan nummer)'} från {invoice.supplier_name}, "
            f"period {invoice.period_start} – {invoice.period_end}"
        ]
        for finding in assessment.result.findings:
            lines.append(f"  - {finding.explanation}")
            if finding.quote:
                lines.append(f"    Avtalet: \"{finding.quote}\"")
    if notes:
        lines.append("Anteckningar från avtalsläsningen:")
        lines.extend(f"  - {note}" for note in notes)
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m contract_tracker.invoices")
    commands = parser.add_subparsers(dest="command", required=True)
    check_command = commands.add_parser("check", help="Check an invoice against its contract")
    check_command.add_argument("--contract", type=Path, required=True, help="Contract as .txt or .pdf")
    check_command.add_argument("--invoice", type=Path, required=True, help="Invoice as .txt or .pdf")
    check_command.add_argument("--terminated-per", type=date.fromisoformat,
                               help="Last day of a terminated contract, YYYY-MM-DD")
    check_command.add_argument("--sender-address", default="anna.svensson@exempelgarden.se")
    check_command.add_argument("--sender-signature",
                               default="Med vänlig hälsning\nAnna Svensson\nFastighets AB Exempelgården",
                               help="Tells the term extraction which contract party we are")
    arguments = parser.parse_args()

    contract_text = read_contract_text(arguments.contract)
    invoice_text = read_contract_text(arguments.invoice)
    sender = SenderContext(address=arguments.sender_address, name="", signature=arguments.sender_signature)
    try:
        extracted = ClaudeCliExtractor().extract(contract_text, sender)
        price_terms = PriceExtractor().extract(contract_text)
        invoice = InvoiceExtractor().extract(invoice_text, price_terms)
    except ExtractionError as error:
        print(f"Extraktionen misslyckades, kör om: {error}", file=sys.stderr)
        sys.exit(EXTRACTION_FAILED)

    assessment = assess(extracted, price_terms, invoice, contract_text, LocalIndexTable(), arguments.terminated_per)
    print(render(assessment, invoice, extracted.notes + price_terms.notes))
    sys.exit(EXIT_CODES[assessment.outcome])


if __name__ == "__main__":
    main()
