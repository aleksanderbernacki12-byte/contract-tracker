from datetime import date
from decimal import Decimal

from dateutil.relativedelta import relativedelta

from contract_tracker.invoices.index_source import IndexSource
from contract_tracker.invoices.price_models import Indexation, PriceLine


class CannotDecide(Exception):
    """The documents do not support a safe answer. The message says why, in Swedish."""


def adjustment_dates(indexation: Indexation, until: date) -> list[date]:
    first = indexation.first_adjustment_date
    if first is None:
        raise CannotDecide("indexklausulen saknar första justeringsdag")
    dates: list[date] = []
    while (adjustment := first + relativedelta(years=len(dates))) <= until:
        dates.append(adjustment)
    return dates


def allowed_unit_price(line: PriceLine, indexation: Indexation | None, index_source: IndexSource, on: date) -> Decimal:
    if indexation is None:
        return line.amount
    if indexation.series == "OTHER":
        raise CannotDecide(f"indexet {indexation.index_name} finns inte i vår indextabell")
    if indexation.comparison_month is None or indexation.comparison_year_offset is None:
        raise CannotDecide("indexklausulen saknar jämförelsemånad")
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
        raise CannotDecide("indexklausulen saknar första justeringsdag")
    assert indexation.comparison_month is not None and indexation.comparison_year_offset is not None
    first_comparison = (first.year + indexation.comparison_year_offset, indexation.comparison_month)
    if first_comparison >= (first.year, first.month):
        raise CannotDecide("jämförelsemånaden ligger inte före justeringen")
    base = (indexation.base_year, indexation.base_month)
    if indexation.method == "from_base":
        if indexation.base_year is None or indexation.base_month is None:
            raise CannotDecide("indexklausulen saknar basmånad")
        if (indexation.base_year, indexation.base_month) >= first_comparison:
            raise CannotDecide("basmånaden ligger inte före första jämförelsemånaden")
    elif base != (None, None) and base != (first_comparison[0] - 1, first_comparison[1]):
        raise CannotDecide("indexklausulen anger en basmånad som inte stämmer med årlig förändring")
    cap, floor = indexation.cap_percent, indexation.floor_percent
    if cap is not None and (cap < 0 or (floor is not None and cap < floor)):
        raise CannotDecide("indexklausulens tak och golv går inte ihop")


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
        raise CannotDecide(f"indexvärdet för {series} {year}-{month:02d} saknas eller är inte publicerat")
    return value
