from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from icalendar import Calendar, Event

from contract_tracker.date_engine import CalendarEvent

PRODUCT_ID = "-//Contract Tracker Spike//SV"


def event_uid(contract_id: str, event: CalendarEvent) -> str:
    # Identity, not content: an amended date updates the existing event instead of duplicating it.
    return str(uuid5(NAMESPACE_URL, f"contract-tracker:{contract_id}:{event.kind}:{event.period}"))


def to_ics(events: list[CalendarEvent], contract_id: str) -> bytes:
    calendar = Calendar.new(prodid=PRODUCT_ID)
    for event in events:
        calendar.add_component(
            Event.new(
                summary=event.title,
                start=event.date,
                end=event.date + timedelta(days=1),
                uid=event_uid(contract_id, event),
            )
        )
    ics: bytes = calendar.to_ical()
    return ics
