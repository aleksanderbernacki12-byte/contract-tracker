from datetime import date
from typing import Any

import pytest

from contract_tracker.date_engine import CalendarEvent, calendar_events
from contract_tracker.models import ContractTerms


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
        "extraction_confidence": 0.95,
    }
    return ContractTerms.model_validate({**fields, **overrides})


def test_base_case_deadline_is_last_valid_day_minus_notice() -> None:
    events = calendar_events(make_terms())
    assert events[:2] == [
        CalendarEvent(
            date=date(2028, 9, 16),
            kind="warning",
            title="Om 14 dagar: sista dagen att säga upp avtal med Städbolaget AB",
        ),
        CalendarEvent(
            date=date(2028, 9, 30),
            kind="deadline",
            title="Sista dagen att säga upp avtal med Städbolaget AB",
        ),
    ]


def deadlines(events: list[CalendarEvent]) -> list[date]:
    return [event.date for event in events if event.kind == "deadline"]


def test_notice_in_days_counts_calendar_days() -> None:
    events = calendar_events(make_terms(notice_period={"value": 90, "unit": "days"}))
    assert deadlines(events)[0] == date(2028, 10, 2)


def test_start_on_31st_clips_deadline_to_month_end() -> None:
    terms = make_terms(effective_date=date(2026, 5, 31), initial_term_months=12)
    assert deadlines(calendar_events(terms))[0] == date(2027, 2, 28)


def test_deadline_can_land_on_leap_day() -> None:
    terms = make_terms(effective_date=date(2025, 6, 1))
    assert deadlines(calendar_events(terms))[0] == date(2028, 2, 29)


def test_start_on_leap_day_ends_day_before_clipped_anniversary() -> None:
    terms = make_terms(
        effective_date=date(2028, 2, 29),
        initial_term_months=12,
        auto_renews=False,
        renewal_term_months=None,
    )
    assert calendar_events(terms)[0].date == date(2029, 2, 27)


def test_fixed_term_contract_gives_only_end_event() -> None:
    terms = make_terms(auto_renews=False, notice_period=None, renewal_term_months=None)
    assert calendar_events(terms) == [
        CalendarEvent(date=date(2028, 12, 31), kind="end", title="Avtal med Städbolaget AB löper ut")
    ]


def test_auto_renewal_covers_initial_term_and_first_renewal() -> None:
    events = calendar_events(make_terms())
    assert [(event.date, event.kind) for event in events] == [
        (date(2028, 9, 16), "warning"),
        (date(2028, 9, 30), "deadline"),
        (date(2029, 9, 16), "warning"),
        (date(2029, 9, 30), "deadline"),
    ]


def test_renewal_periods_are_anchored_to_effective_date() -> None:
    # Chaining period ends would drift Aug 30 -> Aug 27 after a clipped February.
    terms = make_terms(
        effective_date=date(2026, 8, 31),
        initial_term_months=6,
        renewal_term_months=6,
        notice_period={"value": 1, "unit": "months"},
    )
    assert deadlines(calendar_events(terms)) == [date(2027, 1, 27), date(2027, 7, 30)]


@pytest.mark.parametrize(
    "notice_period",
    [{"value": 36, "unit": "months"}, {"value": 40, "unit": "months"}, {"value": 1200, "unit": "days"}],
)
def test_notice_not_shorter_than_initial_term_is_rejected(notice_period: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        calendar_events(make_terms(notice_period=notice_period))
