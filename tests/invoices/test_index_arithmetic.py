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
    with pytest.raises(CannotDecide, match="comparison month"):
        allowed_unit_price(LINE, indexation(comparison_month=None), YEARLY, date(2026, 1, 1))


def test_from_base_without_base_month_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="base month"):
        allowed_unit_price(LINE, indexation(method="from_base"), YEARLY, date(2026, 1, 1))


def test_missing_first_adjustment_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="first adjustment date"):
        adjustment_dates(indexation(first_adjustment_date=None), date(2026, 1, 1))


def test_comparison_month_must_precede_the_adjustment() -> None:
    with pytest.raises(CannotDecide, match="before the adjustment"):
        allowed_unit_price(LINE, indexation(comparison_year_offset=0), YEARLY, date(2026, 1, 1))


def test_same_year_comparison_before_an_april_adjustment_is_valid() -> None:
    april = indexation(comparison_month=1, comparison_year_offset=0, first_adjustment_date=date(2025, 4, 1))
    index = FakeIndex({(2024, 1): "400", (2025, 1): "410"})
    assert allowed_unit_price(LINE, april, index, date(2025, 6, 1)) == Decimal("1025")


def test_from_base_base_month_must_precede_the_first_comparison() -> None:
    late_base = indexation(method="from_base", base_year=2024, base_month=11, comparison_month=11)
    with pytest.raises(CannotDecide, match="base month"):
        allowed_unit_price(LINE, late_base, YEARLY, date(2026, 2, 1))


def test_stepwise_with_a_conflicting_base_month_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="base month"):
        allowed_unit_price(LINE, indexation(base_year=2024, base_month=3), YEARLY, date(2026, 1, 1))


def test_stepwise_with_the_matching_base_month_is_accepted() -> None:
    matching = indexation(base_year=2023, base_month=10)
    assert allowed_unit_price(LINE, matching, YEARLY, date(2026, 1, 1)) == Decimal("1045.5")


def test_cap_below_floor_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="cap and floor"):
        allowed_unit_price(LINE, indexation(cap_percent="1", floor_percent="3"), YEARLY, date(2026, 1, 1))


def test_negative_cap_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="cap and floor"):
        allowed_unit_price(LINE, indexation(cap_percent="-5"), YEARLY, date(2026, 1, 1))


def test_cap_is_measured_from_the_previous_allowed_price() -> None:
    steep = FakeIndex({(2023, 10): "400", (2024, 10): "440", (2025, 10): "484"})
    # 10 % each year, capped at 3 %: 1000 -> 1030 -> 1060.9
    assert allowed_unit_price(LINE, indexation(cap_percent="3"), steep, date(2026, 1, 1)) == Decimal("1060.9")


def test_from_base_cap_is_measured_from_the_previous_allowed_price() -> None:
    steep = FakeIndex({(2023, 11): "400", (2024, 11): "440", (2025, 11): "484"})
    capped = indexation(method="from_base", base_year=2023, base_month=11, comparison_month=11, cap_percent="3")
    assert allowed_unit_price(LINE, capped, steep, date(2026, 2, 1)) == Decimal("1060.9")


def test_floor_ratchets_across_years() -> None:
    wobbly = FakeIndex({(2023, 10): "400", (2024, 10): "390", (2025, 10): "409.5"})
    # 2025: the fall is held at 0 -> 1000; 2026: 1000 * 409.5/390 = 1050
    assert allowed_unit_price(LINE, indexation(floor_percent="0"), wobbly, date(2026, 1, 1)) == Decimal("1050")


def test_cap_and_floor_together() -> None:
    index = FakeIndex({(2023, 10): "400", (2024, 10): "380", (2025, 10): "440"})
    # 2025: -5 % held at 0 -> 1000; 2026: +15.8 % capped at 4 % -> 1040
    assert allowed_unit_price(LINE, indexation(cap_percent="4", floor_percent="0"), index, date(2026, 1, 1)) == Decimal("1040")


def test_missing_previous_value_in_stepwise_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="2023-10"):
        allowed_unit_price(LINE, indexation(), FakeIndex({(2024, 10): "410"}), date(2025, 6, 1))


def test_missing_base_value_cannot_be_decided() -> None:
    from_base = indexation(method="from_base", base_year=2023, base_month=11, comparison_month=11)
    with pytest.raises(CannotDecide, match="2023-11"):
        allowed_unit_price(LINE, from_base, FakeIndex({(2024, 11): "408"}), date(2025, 6, 1))


def test_missing_comparison_offset_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="comparison month"):
        allowed_unit_price(LINE, indexation(comparison_year_offset=None), YEARLY, date(2026, 1, 1))


def test_february_29_adjustments_do_not_drift() -> None:
    leap = indexation(first_adjustment_date=date(2024, 2, 29), comparison_month=1, comparison_year_offset=0)
    assert adjustment_dates(leap, date(2028, 3, 1)) == [
        date(2024, 2, 29), date(2025, 2, 28), date(2026, 2, 28), date(2027, 2, 28), date(2028, 2, 29),
    ]


def test_series_without_any_data_is_not_supported_yet() -> None:
    with pytest.raises(CannotDecide, match="the index series SE_KPIF is not supported yet"):
        allowed_unit_price(LINE, indexation(series="SE_KPIF"), YEARLY, date(2026, 1, 1))
