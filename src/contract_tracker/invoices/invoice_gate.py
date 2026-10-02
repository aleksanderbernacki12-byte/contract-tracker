from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from dateutil.relativedelta import relativedelta

from contract_tracker.invoices.index_source import IndexSource
from contract_tracker.invoices.invoice_check import CheckResult, check
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms
from contract_tracker.models import ContractTerms, ExtractedTerms
from contract_tracker.review_gate import (
    CONFIDENCE_THRESHOLD, MAX_YEARS_FROM_TODAY, extraction_problems, normalize_whitespace, valid_terms,
)

QUOTE_PREVIEW = 60


@dataclass(frozen=True)
class Assessment:
    result: CheckResult | None
    reasons: list[str] = field(default_factory=list)

    @property
    def outcome(self) -> Literal["ok", "deviation", "review"]:
        if self.reasons or self.result is None:
            return "review"
        if any(finding.kind in ("price", "period") for finding in self.result.findings):
            return "deviation"
        return "ok"


def assess(
    extracted: ExtractedTerms,
    price_terms: PriceTerms,
    invoice: InvoiceData,
    contract_text: str,
    index_source: IndexSource,
    terminated_per: date | None,
) -> Assessment:
    reasons = [f"avtalsvillkor: {problem}" for problem in extraction_problems(extracted, contract_text)]
    reasons += price_problems(price_terms, contract_text)
    reasons += invoice_problems(invoice)
    contract_terms = valid_terms(extracted)
    if contract_terms is None:
        return Assessment(None, reasons)
    reasons += start_date_problems(contract_terms, invoice)
    result = check(price_terms, contract_terms, invoice, index_source, terminated_per)
    return Assessment(result, reasons + result.problems)


def start_date_problems(contract_terms: ContractTerms, invoice: InvoiceData) -> list[str]:
    # Replaces the deadline gate's plausibility check: a misread year would otherwise yield a confident period finding.
    reference = invoice.period_start or invoice.invoice_date
    if reference is None:
        return []
    horizon = relativedelta(years=MAX_YEARS_FROM_TODAY)
    if reference - horizon <= contract_terms.effective_date <= reference + horizon:
        return []
    return [f"avtalets startdatum {contract_terms.effective_date} ligger mer än {MAX_YEARS_FROM_TODAY} år från fakturan"]


def price_problems(price_terms: PriceTerms, contract_text: str) -> list[str]:
    reasons = [f"oklart prisvillkor: {ambiguity}" for ambiguity in price_terms.ambiguities]
    if price_terms.extraction_confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"låg säkerhet i prisvillkoren ({price_terms.extraction_confidence})")
    if not price_terms.price_lines:
        reasons.append("avtalet anger inga priser att jämföra med")
    quotes = [line.quote for line in price_terms.price_lines]
    if price_terms.indexation is not None:
        quotes.append(price_terms.indexation.quote)
    source = normalize_whitespace(contract_text)
    reasons += [
        f"citatet \"{quote[:QUOTE_PREVIEW]}\" finns inte ordagrant i avtalet"
        for quote in quotes
        if normalize_whitespace(quote) not in source
    ]
    return reasons


def invoice_problems(invoice: InvoiceData) -> list[str]:
    reasons = [f"oklar faktura: {ambiguity}" for ambiguity in invoice.ambiguities]
    if invoice.extraction_confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"låg säkerhet i fakturaläsningen ({invoice.extraction_confidence})")
    return reasons
