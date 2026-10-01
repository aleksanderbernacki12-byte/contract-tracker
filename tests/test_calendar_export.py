from datetime import date

from icalendar import Calendar

from contract_tracker.calendar_export import to_ics
from contract_tracker.date_engine import CalendarEvent

DEADLINE = CalendarEvent(
    date=date(2028, 9, 30), kind="deadline", title="Sista dagen att säga upp avtal med Städbolaget AB"
)


def test_events_are_all_day_on_their_calendar_date() -> None:
    calendar = Calendar.from_ical(to_ics([DEADLINE]))
    [event] = calendar.events
    assert event.start == date(2028, 9, 30)
    assert event.end == date(2028, 10, 1)
    assert event.summary == DEADLINE.title


def test_uid_is_stable_so_reimport_does_not_duplicate() -> None:
    first = Calendar.from_ical(to_ics([DEADLINE])).events[0].uid
    second = Calendar.from_ical(to_ics([DEADLINE])).events[0].uid
    assert first == second
