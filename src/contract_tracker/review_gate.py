import re
from dataclasses import dataclass, field
from datetime import date

from dateutil.relativedelta import relativedelta
from pydantic import ValidationError

from contract_tracker.date_engine import calendar_events
from contract_tracker.models import ContractTerms, ExtractedTerms

CONFIDENCE_THRESHOLD = 0.85
MAX_YEARS_FROM_TODAY = 10


@dataclass(frozen=True)
class ReviewDecision:
    reasons: list[str] = field(default_factory=list)

    @property
    def needs_review(self) -> bool:
        return bool(self.reasons)


def review(extracted: ExtractedTerms, source_text: str, today: date) -> ReviewDecision:
    reasons = extraction_problems(extracted, source_text)
    terms = valid_terms(extracted)
    if terms is not None:
        reasons.extend(plausibility_problems(terms, today))
    return ReviewDecision(reasons)


def extraction_problems(extracted: ExtractedTerms, source_text: str) -> list[str]:
    reasons: list[str] = []

    quote = extracted.termination_clause_quote
    if quote is not None:
        normalized_quote = normalize_whitespace(quote)
        if not normalized_quote:
            reasons.append("termination_clause_quote is blank")
        elif normalized_quote not in normalize_whitespace(source_text):
            reasons.append("termination_clause_quote not found verbatim in source text")

    reasons.extend(f"ambiguity reported: {ambiguity}" for ambiguity in extracted.ambiguities)

    if extracted.extraction_confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"extraction_confidence {extracted.extraction_confidence} below {CONFIDENCE_THRESHOLD}")

    try:
        ContractTerms.model_validate(extracted.model_dump())
    except ValidationError as error:
        for detail in error.errors():
            location = ".".join(str(part) for part in detail["loc"]) or "terms"
            reasons.append(f"{location}: {detail['msg']}")
    return reasons


def valid_terms(extracted: ExtractedTerms) -> ContractTerms | None:
    try:
        return ContractTerms.model_validate(extracted.model_dump())
    except ValidationError:
        return None


def plausibility_problems(terms: ContractTerms, today: date) -> list[str]:
    problems: list[str] = []
    horizon = relativedelta(years=MAX_YEARS_FROM_TODAY)
    if not today - horizon <= terms.effective_date <= today + horizon:
        problems.append(f"effective_date {terms.effective_date} more than {MAX_YEARS_FROM_TODAY} years from today")

    try:
        events = calendar_events(terms, today)
    except ValueError as error:
        problems.append(str(error))
        return problems

    first_deadline = min((event.date for event in events if event.kind != "warning"), default=None)
    if first_deadline is not None and first_deadline < today:
        problems.append(f"first deadline {first_deadline} has already passed")
    return problems


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()
