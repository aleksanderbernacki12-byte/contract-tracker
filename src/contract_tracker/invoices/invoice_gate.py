import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from dateutil.relativedelta import relativedelta

from contract_tracker.invoices.index_source import IndexSource
from contract_tracker.invoices.invoice_check import CheckResult, check, company_key
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms
from contract_tracker.models import ContractTerms, ExtractedTerms
from contract_tracker.review_gate import (
    CONFIDENCE_THRESHOLD, MAX_YEARS_FROM_TODAY, extraction_problems, normalize_whitespace, valid_terms,
)

QUOTE_PREVIEW = 60
MIN_QUOTE_LENGTH = 8
NUMBER = re.compile(r"\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+|\d+")
INDEX_MENTION = re.compile(
    r"\bKPI|\bCPI\b|\bHI[KC]P\b|index|prisjuster|price adjust|höjs med|increase[sd]? by", re.IGNORECASE
)
INDEX_TERM = r"\b(?:\w*index\w*|KPI\w*|CPI|HI[KC]P|prisjuster\w*|price\s+adjust\w*)\b"
NEGATION = r"\b(?:inte|ej|icke|aldrig|not|no|never|utan|without)\b"
# Only these words may stand between a negation and the index term, so "aldrig med mer än KPI" stays a mention.
NEGATION_GAP = (
    r"(?:\s+(?:föremål|för|av|omfattas|någon|något|några|sker|ske|görs|göras|tillämpas|ska|skall|kommer|att|bli"
    r"|vara|be|subject|to|any|will|shall|is|are|apply|applies|made))"
)
# A qualified negation ("inte oftare än", "not until 2027") means the price is indexed after all.
QUALIFIER = (
    r"\s+(?:oftare|förrän|före|innan|tidigare|senare|mer|mindre|än|under\s+(?:det\s+)?första"
    r"|more|less|often|before|until|prior|earlier|later|than|during\s+the\s+first|in\s+the\s+first)\b"
)
NEGATED_INDEX = re.compile(
    rf"{NEGATION}{NEGATION_GAP}{{0,3}}\s+{INDEX_TERM}(?!{QUALIFIER})"
    rf"|{INDEX_TERM}{NEGATION_GAP}{{0,2}}\s+{NEGATION}(?!{QUALIFIER})",
    re.IGNORECASE,
)
COMPARED_KINDS = ("price", "price_ok", "period")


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
    reasons += counterparty_problems(extracted, price_terms)
    reasons += invoice_problems(invoice)
    contract_terms = valid_terms(extracted)
    if contract_terms is None:
        return Assessment(None, reasons)
    reasons += start_date_problems(contract_terms, invoice, contract_text)
    result = check(price_terms, contract_terms, invoice, index_source, terminated_per)
    reasons += result.problems
    if not any(finding.kind in COMPARED_KINDS for finding in result.findings):
        reasons.append("no invoice line could be compared with the contract")
    return Assessment(result, reasons)


def start_date_problems(contract_terms: ContractTerms, invoice: InvoiceData, contract_text: str) -> list[str]:
    # Replaces the deadline gate's plausibility check: a misread year would otherwise yield a confident period finding.
    problems: list[str] = []
    start_year = contract_terms.effective_date.year
    if str(start_year) not in contract_text:
        problems.append(f"the contract start year {start_year} does not appear in the contract")
    reference = invoice.period_start or invoice.invoice_date
    if reference is not None:
        horizon = relativedelta(years=MAX_YEARS_FROM_TODAY)
        if not reference - horizon <= contract_terms.effective_date <= reference + horizon:
            problems.append(
                f"the contract start date {contract_terms.effective_date} is more than {MAX_YEARS_FROM_TODAY} years from the invoice"
            )
    return problems


def counterparty_problems(extracted: ExtractedTerms, price_terms: PriceTerms) -> list[str]:
    if not extracted.counterparty_name or not price_terms.supplier_name:
        return []
    if company_key(extracted.counterparty_name) == company_key(price_terms.supplier_name):
        return []
    return [
        f"the supplier in the price terms ({price_terms.supplier_name}) is not the contract's counterparty "
        f"({extracted.counterparty_name})"
    ]


def numbers_in(text: str) -> set[int]:
    return {int(re.sub(r"\D", "", match)) for match in NUMBER.findall(text)}


def price_problems(price_terms: PriceTerms, contract_text: str) -> list[str]:
    reasons = [f"unclear price term: {ambiguity}" for ambiguity in price_terms.ambiguities]
    if price_terms.extraction_confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"low confidence in the price terms ({price_terms.extraction_confidence})")
    if not price_terms.price_lines:
        reasons.append("the contract states no prices to compare with")
    quotes = [line.quote for line in price_terms.price_lines]
    if price_terms.indexation is not None:
        quotes.append(price_terms.indexation.quote)
    source = normalize_whitespace(contract_text)
    for quote in quotes:
        if len(normalize_whitespace(quote)) < MIN_QUOTE_LENGTH:
            reasons.append(f"the quote \"{quote[:QUOTE_PREVIEW]}\" is too short to verify")
        elif normalize_whitespace(quote) not in source:
            reasons.append(f"the quote \"{quote[:QUOTE_PREVIEW]}\" is not in the contract word for word")
    reasons += [
        f"the amount {line.amount} for \"{line.description}\" is not in the contract quote"
        for line in price_terms.price_lines
        if int(line.amount) not in numbers_in(line.quote)
    ]
    first_adjustment = price_terms.indexation.first_adjustment_date if price_terms.indexation else None
    if first_adjustment is not None and str(first_adjustment.year) not in contract_text:
        reasons.append(f"the index clause's first adjustment year {first_adjustment.year} does not appear in the contract")
    if price_terms.indexation is None and INDEX_MENTION.search(NEGATED_INDEX.sub(" ", contract_text)):
        reasons.append("the contract mentions an index or price adjustment but no index clause was read")
    return reasons


def invoice_problems(invoice: InvoiceData) -> list[str]:
    reasons = [f"unclear invoice: {ambiguity}" for ambiguity in invoice.ambiguities]
    if invoice.extraction_confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"low confidence in reading the invoice ({invoice.extraction_confidence})")
    if invoice.invoice_date and invoice.period_start:
        year = relativedelta(years=1)
        period_end = invoice.period_end or invoice.period_start
        if not invoice.period_start - year <= invoice.invoice_date <= period_end + year:
            reasons.append(
                f"the invoice date {invoice.invoice_date} is more than a year from the invoice period {invoice.period_start}"
            )
    return reasons
