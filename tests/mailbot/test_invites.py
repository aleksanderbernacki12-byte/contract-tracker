from datetime import date, timedelta

from icalendar import Calendar

from contract_tracker.calendar_export import event_uid
from contract_tracker.date_engine import CalendarEvent
from contract_tracker.mailbot.invites import build_invite

DEADLINE = CalendarEvent(
    date=date(2028, 9, 29), kind="deadline", title="Sista dagen att säga upp avtal med Glans AB", period=0
)


def parsed_invite() -> Calendar:
    return Calendar.from_ical(build_invite(DEADLINE, "ct-7", "bot@example.com", "anna@kund.se"))


def test_invite_is_a_request_with_organizer_and_attendee() -> None:
    calendar = parsed_invite()
    [event] = calendar.events
    assert str(calendar["METHOD"]) == "REQUEST"
    assert str(event["ORGANIZER"]) == "mailto:bot@example.com"
    assert str(event["ATTENDEE"]) == "mailto:anna@kund.se"


def test_invite_is_all_day_on_the_event_date() -> None:
    [event] = parsed_invite().events
    assert event.start == date(2028, 9, 29)
    assert event.end == date(2028, 9, 30)


def test_invite_reminds_fourteen_days_before() -> None:
    [event] = parsed_invite().events
    [alarm] = [component for component in event.subcomponents if component.name == "VALARM"]
    assert alarm.decoded("TRIGGER") == timedelta(days=-14)


def test_invite_uid_matches_ics_export_rule() -> None:
    [event] = parsed_invite().events
    assert str(event.uid) == event_uid("ct-7", DEADLINE)
