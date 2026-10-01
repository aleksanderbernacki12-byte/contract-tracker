from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from icalendar import Calendar, Event

from contract_tracker.date_engine import CalendarEvent

PRODUCT_ID = "-//Contract Tracker Spike//SV"


def to_ics(events: list[CalendarEvent]) -> bytes:
    calendar = Calendar.new(prodid=PRODUCT_ID)
    for event in events:
        calendar.add_component(
            Event.new(
                summary=event.title,
                start=event.date,
                end=event.date + timedelta(days=1),
                # Derived from content so re-importing the same contract updates instead of duplicating.
                uid=uuid5(NAMESPACE_URL, f"contract-tracker:{event.kind}:{event.date}:{event.title}"),
            )
        )
    ics: bytes = calendar.to_ical()
    return ics
