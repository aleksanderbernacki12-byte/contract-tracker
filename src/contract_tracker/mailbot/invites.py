from datetime import timedelta

from icalendar import Alarm, Calendar, Event, vCalAddress

from contract_tracker.calendar_export import PRODUCT_ID, event_uid
from contract_tracker.date_engine import CalendarEvent

REMINDER_DAYS = 14


def build_invite(event: CalendarEvent, contract_id: str, organizer: str, attendee: str) -> bytes:
    invited = vCalAddress(f"mailto:{attendee}")
    invited.params["RSVP"] = "TRUE"
    invited.params["ROLE"] = "REQ-PARTICIPANT"
    calendar_event = Event.new(
        summary=event.title,
        start=event.date,
        end=event.date + timedelta(days=1),
        uid=event_uid(contract_id, event),
        organizer=f"mailto:{organizer}",
        attendees=[invited],
    )
    # The 14-day warning lives inside the invitation instead of being a second event to accept.
    reminder = Alarm()
    reminder.add("action", "DISPLAY")
    reminder.add("description", event.title)
    reminder.add("trigger", timedelta(days=-REMINDER_DAYS))
    calendar_event.add_component(reminder)
    calendar = Calendar.new(prodid=PRODUCT_ID, method="REQUEST", subcomponents=[calendar_event])
    invite: bytes = calendar.to_ical()
    return invite
