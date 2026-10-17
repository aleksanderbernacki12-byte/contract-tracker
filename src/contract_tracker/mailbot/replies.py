from datetime import date

from contract_tracker.date_engine import CalendarEvent
from contract_tracker.mailbot.invites import build_invite
from contract_tracker.mailbot.mail_sender import OutgoingMail
from contract_tracker.mailbot.mail_source import Thread
from contract_tracker.models import ContractTerms, NoticePeriod

SIGNATURE = "Forwardly"
MONTHS = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
FIELD_LABELS = {
    "counterparty_name": "the other party's name",
    "effective_date": "the start date",
    "initial_term_months": "the term",
    "auto_renews": "whether the agreement renews automatically",
    "termination_clause_quote": "the termination clause",
    "open_ended": "whether the agreement runs until further notice",
}


def display_date(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def notice_text(notice: NoticePeriod) -> str:
    return f"{notice.value} {'months' if notice.unit == 'months' else 'days'}"


def reply_subject(subject: str) -> str:
    return subject if subject.lower().startswith("re:") else f"Re: {subject}"


def actionable_events(events: list[CalendarEvent]) -> list[CalendarEvent]:
    deadlines = [event for event in events if event.kind in ("deadline", "option_deadline")]
    return deadlines or [event for event in events if event.kind == "end"]


def summary_lines(terms: ContractTerms) -> list[str]:
    lines = [f"- Start: {display_date(terms.effective_date)}"]
    if terms.open_ended:
        minimum = f", minimum term {terms.initial_term_months} months" if terms.initial_term_months else ""
        lines.append(f"- Term: until further notice{minimum}")
    else:
        lines.append(f"- Term: {terms.initial_term_months} months")
    if terms.auto_renews:
        lines.append(f"- Renewal: automatically for {terms.renewal_term_months} months at a time")
    elif not terms.open_ended:
        lines.append("- Renewal: no automatic renewal")
    lines.append(f"- Notice period: {notice_text(terms.notice_period) if terms.notice_period else 'not stated'}")
    option = terms.extension_option
    if option is not None and option.notice is not None:
        holder = {"us": "You have", "counterparty": f"{terms.counterparty_name} has", "both": "Both parties have"}
        length = f" by {option.extension_months} months" if option.extension_months else ""
        lines.append(
            f"- Option: {holder[option.holder]} the right to extend{length}, "
            f"no later than {notice_text(option.notice)} before the end of the term"
        )
    return lines


def result_reply(
    thread: Thread, terms: ContractTerms, events: list[CalendarEvent], notes: list[str]
) -> OutgoingMail:
    actionable = actionable_events(events)
    if actionable:
        dates = "\n".join(f"- {display_date(event.date)}: {event.title}" for event in actionable)
        dates += "\n\nCalendar invitations follow in separate emails. Each invitation has a reminder 14 days before."
    else:
        notice = notice_text(terms.notice_period) if terms.notice_period else "the agreed period"
        dates = f"No date to watch – the agreement can be terminated at any time with notice of {notice}."
    notes_section = "Worth noting\n" + "\n".join(f"- {note}" for note in notes) + "\n\n" if notes else ""
    body = (
        f"Hi,\n\nWe have read the agreement with {terms.counterparty_name}.\n\n"
        "Summary\n" + "\n".join(summary_lines(terms)) + "\n\n"
        f"Dates to watch\n{dates}\n\n"
        f"{notes_section}"
        f"Basis in the agreement:\n\"{terms.termination_clause_quote}\"\n\n{SIGNATURE}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body, in_reply_to=thread.message_id
    )


def invite_mails(thread: Thread, events: list[CalendarEvent], contract_id: str, bot_address: str) -> list[OutgoingMail]:
    return [
        OutgoingMail(
            to=thread.sender_address,
            subject=f"Calendar: {event.title}",
            body=f"{event.title} – {display_date(event.date)}.\nAccept the invitation to add the date to your calendar.",
            in_reply_to=thread.message_id,
            invite=build_invite(event, contract_id, bot_address, thread.sender_address),
        )
        for event in actionable_events(events)
    ]


def reason_text(reason: str) -> str:
    if reason.startswith("ambiguity reported: "):
        return reason.removeprefix("ambiguity reported: ")
    if reason.startswith("termination_clause_quote not found"):
        return "The quote from the termination clause could not be found word for word in the agreement."
    if reason.startswith("extraction_confidence"):
        return "We are not sure enough of how to read the agreement."
    if reason.startswith("first deadline"):
        return "The first date to watch has already passed."
    if reason.startswith("effective_date") and "years from today" in reason:
        return "The start date looks implausible, more than 10 years from today."
    if reason.startswith("notice period is not shorter"):
        return "The notice period is as long as or longer than the term."
    field, _, _ = reason.partition(":")
    if field == "terms":
        return (
            "The terms of the agreement do not fit together: details on renewal, termination or an option "
            "are missing or contradict each other."
        )
    return f"Missing or unclear: {FIELD_LABELS.get(field, field)}."


def review_reply(
    thread: Thread, counterparty: str | None, reasons: list[str], contract_id: int, operator_address: str
) -> OutgoingMail:
    with_counterparty = f" with {counterparty}" if counterparty else ""
    unclear = "\n".join(f"- {reason_text(reason)}" for reason in reasons)
    body = (
        f"Hi,\n\nWe have read the agreement{with_counterparty} but will not set any dates until this is clarified, "
        "because a wrong date is worse than none.\n\n"
        f"This needs to be clarified:\n{unclear}\n\n"
        f"We will come back with calendar invitations once it is clarified.\n\n{SIGNATURE}\n\nAgreement ID: ct-{contract_id}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body,
        bcc=operator_address, in_reply_to=thread.message_id,
    )


def received_reply(thread: Thread, contract_id: int, operator_address: str) -> OutgoingMail:
    body = (
        "Hi,\n\nThank you, we have received the agreement. During the pilot a person checks every answer before we "
        f"send it, and you will get the answer within two working days.\n\n{SIGNATURE}\n\nAgreement ID: ct-{contract_id}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body,
        bcc=operator_address, in_reply_to=thread.message_id,
    )


def unreadable_reply(thread: Thread, reason: str) -> OutgoingMail:
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject),
        body=f"Hi,\n\nWe could not read the agreement. {reason}\n\n{SIGNATURE}", in_reply_to=thread.message_id,
    )


def technical_error_reply(thread: Thread, operator_address: str) -> OutgoingMail:
    body = (
        "Hi,\n\nWe ran into a technical error while reading the agreement. "
        f"We will get back to you as soon as we have looked into it.\n\n{SIGNATURE}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body,
        bcc=operator_address, in_reply_to=thread.message_id,
    )
