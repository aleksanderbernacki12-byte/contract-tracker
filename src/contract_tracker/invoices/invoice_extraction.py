import anthropic

from contract_tracker.api_extraction import run_claude_api
from contract_tracker.extraction import run_claude_cli
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms
from contract_tracker.review_gate import normalize_whitespace

INVOICE_SYSTEM_PROMPT = """You read a supplier invoice so that it can be checked against the contract it was issued
under. You get the contract's price lines as "Contract line N", each with the contract text it comes from, followed by
the invoice.

Rules:
- Extract only what the invoice states. Never calculate amounts or quantities.
- If a field is not stated, answer null. Never guess.
- Amounts are excluding VAT, written with a dot as the decimal separator and no thousands separator. Do not
  include VAT, rounding (öresavrundning) or total lines in lines. If the invoice states line amounts only
  including VAT, do not convert them; describe it in ambiguities.
- period_start and period_end are the service period the invoice charges for, stated in the header or in the
  line texts. A period stated as a month, quarter or year, such as "mars 2026" or "Q1 2026", runs from its first
  to its last day; this conversion is not a calculation. If the invoice only states an invoice date or a due
  date, answer null. A period counted from another date, such as "kommande kvartal", is a calculation; answer null.
- If lines charge for different periods, such as a fee for April and hours worked in March, or a line covers
  another period than period_start to period_end, describe it in ambiguities.
- If the document is a credit note (kreditfaktura) or credits an earlier invoice, describe it in ambiguities.
- Give quantity and unit_price when the invoice states them. amount is the line total excluding VAT.
- contract_line is the number N of the "Contract line N" that the invoice line charges for. Match by what is charged,
  not by price: the invoiced price may differ from the contract price because of indexation or overcharging, and
  a different price is never a reason to answer null or to set match_certain to false.
- Answer null for contract_line only when no price line could cover the invoice line, for example a product the
  contract does not price. Work billed by the hour belongs to an hourly price line when the contract has one.
- match_certain is false if more than one price line could fit, if you are unsure which one fits, or if you
  answer null but a price line might cover the line. It is also false when the invoice line bills a different
  unit than the price line, for example days or a lump sum against an hourly rate. A different period length,
  such as a monthly invoice line against a yearly fee, is not a different unit.
- supplier_name and supplier_org_number belong to the issuer of the invoice. currency is the ISO 4217 code of the
  invoice amounts.
- Use ambiguities only for the cases above or when the invoice leaves the period, the amounts or the supplier
  unclear or contradictory. Write them in English.
- extraction_confidence is your honest probability that every field is correct."""

UNIT_LABELS = {
    "month": "per month",
    "quarter": "per quarter",
    "year": "per year",
    "hour": "per hour",
    "item": "per item",
    "one_off": "one-off amount",
}


def build_invoice_content(invoice_text: str, price_terms: PriceTerms) -> str:
    contract_lines = "\n".join(
        f"Contract line {number}: {line.description} — {line.amount} {line.currency} {UNIT_LABELS[line.unit]}. "
        f"Contract text: \"{normalize_whitespace(line.quote)}\""
        for number, line in enumerate(price_terms.price_lines)
    ) or "(the contract states no price lines)"
    return f"=== CONTRACT PRICE LINES ===\n{contract_lines}\n\n=== INVOICE ===\n{invoice_text}"


class InvoiceExtractor:
    def __init__(self, client: anthropic.Anthropic | None = None) -> None:
        # Without a client it runs on the Claude Code subscription, which is only for synthetic test documents.
        self.client = client

    def extract(self, invoice_text: str, price_terms: PriceTerms) -> InvoiceData:
        content = build_invoice_content(invoice_text, price_terms)
        if self.client is None:
            return run_claude_cli(INVOICE_SYSTEM_PROMPT, content, InvoiceData)
        return run_claude_api(self.client, INVOICE_SYSTEM_PROMPT, content, InvoiceData)
