from contract_tracker.extraction import run_claude_cli
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms

INVOICE_SYSTEM_PROMPT = """You read a supplier invoice so that it can be checked against the contract it was issued
under. You get the contract's price lines, numbered from 0, followed by the invoice.

Rules:
- Extract only what the invoice states. Never calculate amounts, quantities or dates.
- If a field is not stated, answer null. Never guess.
- Amounts are excluding VAT, written with a dot as the decimal separator and no thousands separator. Do not
  include VAT, rounding (öresavrundning) or total lines in lines.
- period_start and period_end are the service period the invoice charges for, as stated on the invoice. If the
  invoice only states an invoice date or a due date, answer null.
- Give quantity and unit_price when the invoice states them. amount is the line total excluding VAT.
- contract_line is the number of the contract price line that the invoice line charges for. Answer null when no
  price line covers it, for example extra work or a product the contract does not price.
- match_certain is false if more than one price line could fit or you are unsure which one fits. It is also
  false when the invoice line bills a different unit than the price line, for example days or a lump sum against
  an hourly rate.
- supplier_name and supplier_org_number belong to the issuer of the invoice. currency is the ISO 4217 code of the
  invoice amounts.
- Use ambiguities only when the invoice leaves the period, the amounts or the supplier unclear or
  contradictory. Write them in Swedish.
- extraction_confidence is your honest probability that every field is correct."""


def build_invoice_content(invoice_text: str, price_terms: PriceTerms) -> str:
    contract_lines = "\n".join(
        f"Avtalsrad {number}: {line.description} — {line.amount} {line.currency} per {line.unit}"
        for number, line in enumerate(price_terms.price_lines)
    ) or "(avtalet anger inga prisrader)"
    return f"=== AVTALETS PRISRADER ===\n{contract_lines}\n\n=== FAKTURA ===\n{invoice_text}"


class InvoiceExtractor:
    def extract(self, invoice_text: str, price_terms: PriceTerms) -> InvoiceData:
        return run_claude_cli(INVOICE_SYSTEM_PROMPT, build_invoice_content(invoice_text, price_terms), InvoiceData)
