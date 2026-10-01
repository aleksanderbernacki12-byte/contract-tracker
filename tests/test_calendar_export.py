from dataclasses import replace
from datetime import date

from icalendar import Calendar

from contract_tracker.calendar_export import to_ics
from contract_tracker.date_engine import CalendarEvent

DEADLINE = CalendarEvent(
    date=date(2028, 9, 29), kind="deadline", title="Sista dagen att säga upp avtal med Städbolaget AB", period=0
)


def uid(event: CalendarEvent, contract_id: str = "avtal-1") -> str:
    return str(Calendar.from_ical(to_ics([event], contract_id)).events[0].uid)


def test_events_are_all_day_on_their_calendar_date() -> None:
    [event] = Calendar.from_ical(to_ics([DEADLINE], "avtal-1")).events
    assert event.start == date(2028, 9, 29)
    assert event.end == date(2028, 9, 30)
    assert event.summary == DEADLINE.title


def test_uid_is_stable_so_reimport_does_not_duplicate() -> None:
    assert uid(DEADLINE) == uid(DEADLINE)


def test_uid_survives_changed_date_and_title() -> None:
    amended = replace(DEADLINE, date=date(2028, 6, 30), title="Sista dagen att säga upp avtal med Glans AB")
    assert uid(amended) == uid(DEADLINE)


def test_uid_differs_between_contracts() -> None:
    assert uid(DEADLINE, "avtal-1") != uid(DEADLINE, "avtal-2")


def test_uid_differs_between_periods_and_kinds() -> None:
    uids = {uid(DEADLINE), uid(replace(DEADLINE, period=1)), uid(replace(DEADLINE, kind="warning"))}
    assert len(uids) == 3
