from datetime import date
from decimal import Decimal

import pytest

from contract_tracker.invoices.invoice_check import CannotDecide, adjustment_dates, allowed_unit_price
from tests.invoices.helpers import FakeIndex, indexation, price_line

YEARLY = FakeIndex({(2023, 10): "400", (2024, 10): "410", (2025, 10): "418.2"})
LINE = price_line(amount="1000", unit="year")


def test_adjustments_are_yearly_from_the_first_date() -> None:
    assert adjustment_dates(indexation(), date(2026, 3, 1)) == [date(2025, 1, 1), date(2026, 1, 1)]


def test_no_indexation_keeps_the_contract_price() -> None:
    assert allowed_unit_price(LINE, None, YEARLY, date(2026, 3, 1)) == Decimal("1000")


def test_before_the_first_adjustment_the_contract_price_applies() -> None:
    assert allowed_unit_price(LINE, indexation(), YEARLY, date(2024, 12, 31)) == Decimal("1000")


def test_stepwise_compounds_each_years_change() -> None:
    # 1000 * 410/400 = 1025, then 1025 * 418.2/410 = 1045.5
    assert allowed_unit_price(LINE, indexation(), YEARLY, date(2026, 1, 1)) == Decimal("1045.5")


def test_cap_limits_each_adjustment() -> None:
    steep = FakeIndex({(2023, 10): "400", (2024, 10): "440"})
    capped = indexation(cap_percent="3")
    assert allowed_unit_price(LINE, capped, steep, date(2025, 6, 1)) == Decimal("1030")


def test_floor_zero_stops_prices_from_falling() -> None:
    falling = FakeIndex({(2023, 10): "400", (2024, 10): "390"})
    assert allowed_unit_price(LINE, indexation(floor_percent="0"), falling, date(2025, 6, 1)) == Decimal("1000")


def test_from_base_always_compares_with_the_base_month() -> None:
    base = FakeIndex({(2023, 11): "400", (2024, 11): "408", (2025, 11): "416"})
    from_base = indexation(method="from_base", base_year=2023, base_month=11, comparison_month=11)
    assert allowed_unit_price(LINE, from_base, base, date(2026, 2, 1)) == Decimal("1040")


def test_missing_index_value_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="2026-10"):
        allowed_unit_price(LINE, indexation(), YEARLY, date(2027, 1, 1))


def test_other_index_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="Avfallsindex"):
        allowed_unit_price(LINE, indexation(series="OTHER", index_name="Avfallsindex A12:1"), YEARLY, date(2026, 1, 1))


def test_missing_comparison_month_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="jämförelsemånad"):
        allowed_unit_price(LINE, indexation(comparison_month=None), YEARLY, date(2026, 1, 1))


def test_from_base_without_base_month_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="basmånad"):
        allowed_unit_price(LINE, indexation(method="from_base"), YEARLY, date(2026, 1, 1))


def test_missing_first_adjustment_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="första justeringsdag"):
        adjustment_dates(indexation(first_adjustment_date=None), date(2026, 1, 1))
