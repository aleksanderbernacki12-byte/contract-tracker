from datetime import date
from typing import Any

import pytest

from contract_tracker.date_engine import CalendarEvent, add_working_days, calendar_events
from contract_tracker.models import ContractTerms

BEFORE_START = date(2025, 1, 1)


def make_terms(**overrides: Any) -> ContractTerms:
    fields: dict[str, Any] = {
        "counterparty_name": "Städbolaget AB",
        "effective_date": date(2026, 1, 1),
        "initial_term_months": 36,
        "notice_period": {"value": 3, "unit": "months"},
        "auto_renews": True,
        "renewal_term_months": 12,
        "termination_clause_quote": "Avtalet löper i 36 månader.",
        "financial_milestones": [],
        "extension_option": None,
        "open_ended": False,
        "extraction_confidence": 0.95,
    }
    return ContractTerms.model_validate({**fields, **overrides})


def test_base_case_deadline_is_last_valid_day_minus_notice_moved_off_saturday() -> None:
    events = calendar_events(make_terms(), BEFORE_START)
    assert events[:2] == [
        CalendarEvent(
            date=date(2028, 9, 15),
            kind="warning",
            title="In 14 days: last day to give notice on the agreement with Städbolaget AB",
        ),
        CalendarEvent(
            date=date(2028, 9, 29),
            kind="deadline",
            title="Last day to give notice on the agreement with Städbolaget AB",
        ),
    ]


def deadlines(events: list[CalendarEvent]) -> list[date]:
    return [event.date for event in events if event.kind == "deadline"]


def test_notice_in_days_counts_calendar_days() -> None:
    events = calendar_events(make_terms(notice_period={"value": 90, "unit": "days"}), BEFORE_START)
    assert deadlines(events)[0] == date(2028, 10, 2)


def test_start_on_31st_clips_deadline_to_month_end() -> None:
    terms = make_terms(effective_date=date(2026, 5, 31), initial_term_months=12)
    # Clipped to Sunday 2027-02-28, then moved to Friday.
    assert deadlines(calendar_events(terms, BEFORE_START))[0] == date(2027, 2, 26)


def test_deadline_can_land_on_leap_day() -> None:
    terms = make_terms(effective_date=date(2025, 6, 1))
    assert deadlines(calendar_events(terms, BEFORE_START))[0] == date(2028, 2, 29)


def test_start_on_leap_day_ends_day_before_clipped_anniversary() -> None:
    terms = make_terms(
        effective_date=date(2028, 2, 29),
        initial_term_months=12,
        auto_renews=False,
        renewal_term_months=None,
    )
    assert calendar_events(terms, BEFORE_START)[0].date == date(2029, 2, 27)


def test_fixed_term_contract_gives_only_end_event() -> None:
    terms = make_terms(auto_renews=False, notice_period=None, renewal_term_months=None)
    assert calendar_events(terms, BEFORE_START) == [
        CalendarEvent(date=date(2028, 12, 31), kind="end", title="Agreement with Städbolaget AB expires")
    ]


def test_auto_renewal_covers_initial_term_and_first_renewal() -> None:
    events = calendar_events(make_terms(), BEFORE_START)
    assert [(event.date, event.kind) for event in events] == [
        (date(2028, 9, 15), "warning"),
        (date(2028, 9, 29), "deadline"),
        (date(2029, 9, 14), "warning"),
        (date(2029, 9, 28), "deadline"),
    ]


def test_renewal_periods_are_anchored_to_effective_date() -> None:
    # Chaining period ends would drift Aug 30 -> Aug 27 after a clipped February.
    terms = make_terms(
        effective_date=date(2026, 8, 31),
        initial_term_months=6,
        renewal_term_months=6,
        notice_period={"value": 1, "unit": "months"},
    )
    assert deadlines(calendar_events(terms, BEFORE_START)) == [date(2027, 1, 27), date(2027, 7, 30)]


@pytest.mark.parametrize(
    "notice_period",
    [{"value": 36, "unit": "months"}, {"value": 40, "unit": "months"}, {"value": 1200, "unit": "days"}],
)
def test_notice_not_shorter_than_initial_term_is_rejected(notice_period: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        calendar_events(make_terms(notice_period=notice_period), BEFORE_START)


def test_passed_deadline_rolls_to_next_renewal_period() -> None:
    events = calendar_events(make_terms(), date(2028, 10, 1))
    assert deadlines(events) == [date(2029, 9, 28), date(2030, 9, 30)]


def test_deadline_today_is_still_upcoming() -> None:
    events = calendar_events(make_terms(), date(2028, 9, 29))
    assert deadlines(events)[0] == date(2028, 9, 29)


def test_rolls_across_many_renewal_periods() -> None:
    events = calendar_events(make_terms(), date(2035, 1, 1))
    assert deadlines(events) == [date(2035, 9, 28), date(2036, 9, 30)]


def test_fixed_term_end_is_not_rolled() -> None:
    terms = make_terms(auto_renews=False, notice_period=None, renewal_term_months=None)
    assert calendar_events(terms, date(2030, 1, 1))[0].date == date(2028, 12, 31)


def test_too_long_notice_is_rejected_even_after_rolling() -> None:
    with pytest.raises(ValueError):
        calendar_events(make_terms(notice_period={"value": 36, "unit": "months"}), date(2035, 1, 1))


def test_deadline_on_public_holiday_moves_to_previous_working_day() -> None:
    # 2030-05-30 is Kristi himmelsfärdsdag.
    terms = make_terms(effective_date=date(2026, 12, 1), initial_term_months=48, notice_period={"value": 6, "unit": "months"})
    assert deadlines(calendar_events(terms, BEFORE_START))[0] == date(2030, 5, 29)


def test_deadline_moves_past_consecutive_days_off() -> None:
    # Juldagen 2027-12-25 (Saturday) -> julafton -> Thursday 2027-12-23.
    terms = make_terms(effective_date=date(2027, 3, 26), initial_term_months=12)
    assert deadlines(calendar_events(terms, BEFORE_START))[0] == date(2027, 12, 23)


def make_option_terms(holder: str) -> ContractTerms:
    return make_terms(
        effective_date=date(2027, 1, 1),
        initial_term_months=24,
        auto_renews=False,
        notice_period=None,
        renewal_term_months=None,
        extension_option={"holder": holder, "extension_months": 12, "notice": {"value": 3, "unit": "months"}},
    )


def test_extension_option_gives_option_deadline_and_end() -> None:
    assert calendar_events(make_option_terms("us"), BEFORE_START) == [
        CalendarEvent(
            date=date(2028, 9, 15),
            kind="warning",
            title="In 14 days: last day to give notice of extending the agreement with Städbolaget AB",
        ),
        CalendarEvent(
            date=date(2028, 9, 29),
            kind="option_deadline",
            title="Last day to give notice of extending the agreement with Städbolaget AB",
        ),
        CalendarEvent(date=date(2028, 12, 31), kind="end", title="Agreement with Städbolaget AB expires"),
    ]


def test_counterparty_option_names_who_decides() -> None:
    events = calendar_events(make_option_terms("counterparty"), BEFORE_START)
    [option] = [event for event in events if event.kind == "option_deadline"]
    assert option.title == "Last day for Städbolaget AB to give notice of extending the agreement"


def test_option_deadline_is_not_rolled_forward() -> None:
    events = calendar_events(make_option_terms("us"), date(2029, 6, 1))
    assert [event.date for event in events if event.kind == "option_deadline"] == [date(2028, 9, 29)]



def make_open_ended_terms(initial_term_months: int | None) -> ContractTerms:
    return make_terms(
        effective_date=date(2027, 1, 1),
        open_ended=True,
        initial_term_months=initial_term_months,
        auto_renews=False,
        renewal_term_months=None,
    )


def test_open_ended_contract_without_minimum_term_has_no_events() -> None:
    assert calendar_events(make_open_ended_terms(None), BEFORE_START) == []


def test_open_ended_minimum_term_gives_one_deadline() -> None:
    events = calendar_events(make_open_ended_terms(12), BEFORE_START)
    assert [(event.date, event.kind) for event in events] == [
        (date(2027, 9, 16), "warning"),
        (date(2027, 9, 30), "deadline"),
    ]


def test_open_ended_after_minimum_term_has_no_events() -> None:
    assert calendar_events(make_open_ended_terms(12), date(2027, 10, 1)) == []


def test_periods_are_numbered_from_effective_date_when_rolling() -> None:
    events = calendar_events(make_terms(), date(2028, 10, 1))
    assert [event.period for event in events if event.kind == "deadline"] == [1, 2]


def test_working_days_skip_the_weekend() -> None:
    # 2026-10-23 is a Friday.
    assert add_working_days(date(2026, 10, 23), 2) == date(2026, 10, 27)


def test_working_days_skip_public_holidays() -> None:
    # 2026-12-24 to 2026-12-26 are days off, 2026-12-27 is a Sunday.
    assert add_working_days(date(2026, 12, 23), 2) == date(2026, 12, 29)
