import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from dateutil.relativedelta import relativedelta

from contract_tracker.date_engine import last_valid_day
from contract_tracker.invoices.index_source import IndexSource
from contract_tracker.invoices.price_models import Indexation, InvoiceData, InvoiceLine, PriceLine, PriceTerms
from contract_tracker.models import ContractTerms

TOLERANCE = Decimal("1.00")
# SCB publishes the yearly change rounded to 0.1 percentage points, and suppliers often round prices to whole
# kronor, so each adjustment may legitimately land up to 0.05 % plus 1 krona above the exact index ratio.
INDEX_ROUNDING = Decimal("0.0005")
MONTHS_PER_UNIT = {"month": 1, "quarter": 3, "year": 12}
COMPANY_FORMS = {"ab", "aktiebolag", "ltd", "limited", "inc", "publ"}


@dataclass(frozen=True)
class Finding:
    kind: Literal["price", "price_ok", "period", "unmatched_line"]
    invoice_line: int | None
    invoiced: Decimal | None
    allowed: Decimal | None
    difference: Decimal | None
    explanation: str
    quote: str | None = None


@dataclass(frozen=True)
class CheckResult:
    findings: list[Finding] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


class CannotDecide(Exception):
    """The documents do not support a safe answer. The message says why, in English."""


def adjustment_dates(indexation: Indexation, until: date) -> list[date]:
    first = indexation.first_adjustment_date
    if first is None:
        raise CannotDecide("the index clause has no first adjustment date")
    dates: list[date] = []
    while (adjustment := first + relativedelta(years=len(dates))) <= until:
        dates.append(adjustment)
    return dates


def allowed_unit_price(line: PriceLine, indexation: Indexation | None, index_source: IndexSource, on: date) -> Decimal:
    if indexation is None:
        return line.amount
    if indexation.series == "OTHER":
        raise CannotDecide(f"the index {indexation.index_name} is not in our index table")
    if indexation.comparison_month is None or indexation.comparison_year_offset is None:
        raise CannotDecide("the index clause has no comparison month")
    check_indexation_is_consistent(indexation)
    base_value: Decimal | None = None
    if indexation.method == "from_base":
        assert indexation.base_year is not None and indexation.base_month is not None
        base_value = index_value(index_source, indexation.series, indexation.base_year, indexation.base_month)

    price = line.amount
    for adjustment in adjustment_dates(indexation, on):
        comparison_year = adjustment.year + indexation.comparison_year_offset
        current = index_value(index_source, indexation.series, comparison_year, indexation.comparison_month)
        if base_value is None:
            previous = index_value(index_source, indexation.series, comparison_year - 1, indexation.comparison_month)
            candidate = price * current / previous
        else:
            candidate = line.amount * current / base_value
        price = clamp(candidate, price, indexation)
    return price


def check_indexation_is_consistent(indexation: Indexation) -> None:
    first = indexation.first_adjustment_date
    if first is None:
        raise CannotDecide("the index clause has no first adjustment date")
    assert indexation.comparison_month is not None and indexation.comparison_year_offset is not None
    first_comparison = (first.year + indexation.comparison_year_offset, indexation.comparison_month)
    if first_comparison >= (first.year, first.month):
        raise CannotDecide("the comparison month is not before the adjustment")
    base = (indexation.base_year, indexation.base_month)
    if indexation.method == "from_base":
        if indexation.base_year is None or indexation.base_month is None:
            raise CannotDecide("the index clause has no base month")
        if (indexation.base_year, indexation.base_month) >= first_comparison:
            raise CannotDecide("the base month is not before the first comparison month")
    elif base != (None, None) and base != (first_comparison[0] - 1, first_comparison[1]):
        raise CannotDecide("the index clause states a base month that does not fit an annual change")
    cap, floor = indexation.cap_percent, indexation.floor_percent
    if cap is not None and (cap < 0 or (floor is not None and cap < floor)):
        raise CannotDecide("the index clause's cap and floor contradict each other")


def clamp(candidate: Decimal, previous: Decimal, indexation: Indexation) -> Decimal:
    # Caps and floors limit each adjustment, so they are measured from the previous allowed price.
    if indexation.cap_percent is not None:
        candidate = min(candidate, previous * (1 + indexation.cap_percent / 100))
    if indexation.floor_percent is not None:
        candidate = max(candidate, previous * (1 + indexation.floor_percent / 100))
    return candidate


def index_value(index_source: IndexSource, series: str, year: int, month: int) -> Decimal:
    value = index_source.value(series, year, month)
    if value is None:
        if not index_source.has_series(series):
            raise CannotDecide(f"the index series {series} is not supported yet")
        raise CannotDecide(f"the index value for {series} {year}-{month:02d} is missing or not yet published")
    return value


def check(
    price_terms: PriceTerms,
    contract_terms: ContractTerms,
    invoice: InvoiceData,
    index_source: IndexSource,
    terminated_per: date | None,
) -> CheckResult:
    problems = supplier_problems(price_terms, invoice) + shared_fixed_fees(price_terms, invoice)
    first_adjustment = price_terms.indexation.first_adjustment_date if price_terms.indexation else None
    if first_adjustment is not None and first_adjustment <= contract_terms.effective_date:
        problems.append("the index clause's first adjustment is not after the contract start")
    start, end, currency = invoice.period_start, invoice.period_end, invoice.currency
    if start is None or end is None:
        return CheckResult(problems=[*problems, "the invoice states no period"])
    if end < start:
        return CheckResult(problems=[*problems, "the invoice period ends before it starts"])
    if currency is None:
        return CheckResult(problems=[*problems, "the invoice states no currency"])

    try:
        outside_explanation = period_check(contract_terms, start, end, terminated_per)
    except CannotDecide as reason:
        return CheckResult(problems=[*problems, str(reason)])
    if outside_explanation is not None:
        return outside_contract_result(outside_explanation, invoice, price_terms, start, end, currency, problems)

    findings: list[Finding] = []
    for number, line in enumerate(invoice.lines):
        try:
            findings.append(line_check(number, line, price_terms, start, end, currency, index_source))
        except CannotDecide as reason:
            problems.append(f"line {number + 1}: {reason}")
    return CheckResult(findings, problems)


def period_check(
    contract_terms: ContractTerms,
    start: date,
    end: date,
    terminated_per: date | None,
) -> str | None:
    effective = contract_terms.effective_date
    if terminated_per is not None and terminated_per < effective:
        raise CannotDecide("the termination date is before the contract start")
    if end < effective:
        return f"The invoice covers {start} to {end}, before the contract started on {effective}."
    if start < effective:
        raise CannotDecide("the invoice period starts before the contract start but ends after it")

    contract_end = terminated_per if terminated_per is not None else fixed_term_end(contract_terms)
    if contract_end is None or end <= contract_end:
        return None
    if start <= contract_end:
        raise CannotDecide("the invoice period runs past the end of the contract")
    if terminated_per is None and contract_terms.extension_option is not None:
        raise CannotDecide("the contract may have been extended through the option")
    return f"The invoice covers {start} to {end}, after the contract ended on {contract_end}."


def outside_contract_result(
    explanation: str,
    invoice: InvoiceData,
    price_terms: PriceTerms,
    start: date,
    end: date,
    currency: str,
    problems: list[str],
) -> CheckResult:
    findings: list[Finding] = []
    problems = list(problems)
    charged = Decimal(0)
    for number, line in enumerate(invoice.lines):
        try:
            contract_line = matched_contract_line(line, price_terms, currency)
        except CannotDecide as reason:
            problems.append(f"line {number + 1}: {reason}")
            continue
        if contract_line is None:
            findings.append(unmatched_line_finding(number, line, currency))
            continue
        try:
            line_multiplier(line, contract_line, start, end)
        except CannotDecide as reason:
            problems.append(f"line {number + 1}: {reason}")
            continue
        charged += line.amount
    if charged <= 0:
        problems.append("the invoice has no contracted amounts to assess")
        return CheckResult(findings, problems)
    period_explanation = f"{explanation} Contracted amounts of {money(charged, currency)} have no basis in the contract."
    return CheckResult([Finding("period", None, charged, Decimal(0), charged, period_explanation), *findings], problems)


def fixed_term_end(terms: ContractTerms) -> date | None:
    if terms.open_ended or terms.auto_renews or terms.initial_term_months is None:
        return None
    return last_valid_day(terms.effective_date, terms.initial_term_months)


def matched_contract_line(line: InvoiceLine, price_terms: PriceTerms, currency: str) -> PriceLine | None:
    if line.amount < 0:
        raise CannotDecide("credit lines (negative amounts) are not assessed automatically")
    if not line.match_certain:
        raise CannotDecide(f"uncertain match of \"{line.description}\" to the contract")
    if line.contract_line is None:
        return None
    if not 0 <= line.contract_line < len(price_terms.price_lines):
        raise CannotDecide(f"\"{line.description}\" is matched to a contract line that does not exist")
    contract_line = price_terms.price_lines[line.contract_line]
    if currency != contract_line.currency:
        raise CannotDecide(f"the invoice is in {currency} but the contract in {contract_line.currency}")
    return contract_line


def unmatched_line_finding(number: int, line: InvoiceLine, currency: str) -> Finding:
    explanation = (f"The line \"{line.description}\" ({money(line.amount, currency)}) is not in the contract. "
                   "Check whether it was ordered.")
    return Finding("unmatched_line", number, line.amount, None, None, explanation)


def line_check(
    number: int,
    line: InvoiceLine,
    price_terms: PriceTerms,
    start: date,
    end: date,
    currency: str,
    index_source: IndexSource,
) -> Finding:
    contract_line = matched_contract_line(line, price_terms, currency)
    if contract_line is None:
        return unmatched_line_finding(number, line, currency)
    indexation = price_terms.indexation
    if indexation is not None and any(start < adjustment for adjustment in adjustment_dates(indexation, end)):
        raise CannotDecide("the invoice period spans an index adjustment")

    multiplier = line_multiplier(line, contract_line, start, end)
    unit_price = allowed_unit_price(contract_line, indexation, index_source, start)

    allowed = to_cents(unit_price * multiplier)
    invoiced = line.amount
    difference = to_cents(invoiced - allowed)
    adjustments = len(adjustment_dates(indexation, start)) if indexation is not None else 0
    rounding_band = to_cents((unit_price * INDEX_ROUNDING + 1) * adjustments * multiplier)
    if TOLERANCE < difference <= rounding_band:
        raise CannotDecide("the difference is so small that it may come from a rounded index change")
    indexed = f" The allowed price includes indexation by {indexation.index_name}." if indexation else ""
    if difference <= TOLERANCE:
        explanation = f"\"{line.description}\": invoiced {money(invoiced, currency)}, allowed {money(allowed, currency)}.{indexed}"
        return Finding("price_ok", number, invoiced, allowed, difference, explanation, contract_line.quote)
    explanation = (
        f"\"{line.description}\": invoiced {money(invoiced, currency)}, allowed by the contract "
        f"{money(allowed, currency)}. Overcharge {money(difference, currency)}.{indexed}"
    )
    return Finding("price", number, invoiced, allowed, difference, explanation, contract_line.quote)


def line_multiplier(line: InvoiceLine, contract_line: PriceLine, start: date, end: date) -> Decimal:
    # The total and unit price × quantity must agree before anything is judged, so a misread amount goes to review.
    if line.unit_price is not None and line.quantity is not None:
        if abs(to_cents(line.unit_price * line.quantity) - line.amount) > TOLERANCE:
            raise CannotDecide("unit price × quantity does not match the line amount")
    if contract_line.unit in MONTHS_PER_UNIT:
        months = whole_months(start, end)
        if months is None:
            raise CannotDecide("the invoice covers a partial period")
        multiplier = Decimal(months) / MONTHS_PER_UNIT[contract_line.unit]
    elif contract_line.unit == "one_off":
        multiplier = Decimal(1)
    else:
        if line.unit_price is None or line.quantity is None:
            raise CannotDecide(f"\"{line.description}\" has no unit price or quantity")
        multiplier = line.quantity
    if is_fixed_fee(contract_line) and line.quantity is not None and line.quantity not in (Decimal(1), multiplier):
        raise CannotDecide("the stated quantity does not match the contract's unit and the period")
    return multiplier


def shared_fixed_fees(price_terms: PriceTerms, invoice: InvoiceData) -> list[str]:
    uses = Counter(
        line.contract_line
        for line in invoice.lines
        if line.contract_line is not None
        and 0 <= line.contract_line < len(price_terms.price_lines)
        and is_fixed_fee(price_terms.price_lines[line.contract_line])
    )
    return [
        f"several invoice lines charge the same fixed fee: {price_terms.price_lines[number].description}"
        for number, count in uses.items()
        if count > 1
    ]


def is_fixed_fee(contract_line: PriceLine) -> bool:
    return contract_line.unit in MONTHS_PER_UNIT or contract_line.unit == "one_off"


def whole_months(start: date, end: date) -> int | None:
    if end < start or start.day != 1 or (end + timedelta(days=1)).day != 1:
        return None
    return (end.year - start.year) * 12 + end.month - start.month + 1


def supplier_problems(price_terms: PriceTerms, invoice: InvoiceData) -> list[str]:
    contract_number, invoice_number = digits(price_terms.supplier_org_number), digits(invoice.supplier_org_number)
    if contract_number and invoice_number:
        if contract_number == invoice_number:
            return []
        return [
            f"the supplier's company number on the invoice ({invoice.supplier_org_number}) "
            f"does not match the contract's ({price_terms.supplier_org_number})"
        ]
    if price_terms.supplier_name and invoice.supplier_name:
        same = company_key(price_terms.supplier_name) == company_key(invoice.supplier_name)
    else:
        return ["the supplier on the invoice cannot be compared with the contract"]
    if same:
        return []
    return [f"the supplier on the invoice ({invoice.supplier_name}) does not match the contract's ({price_terms.supplier_name})"]


def digits(text: str | None) -> str:
    return re.sub(r"\D", "", text) if text else ""


def company_key(name: str) -> str:
    words = re.sub(r"[.,()]", " ", name).casefold().split()
    return " ".join(word for word in words if word not in COMPANY_FORMS)


def to_cents(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def money(amount: Decimal, currency: str) -> str:
    return f"{to_cents(amount):,.2f} {currency}"
