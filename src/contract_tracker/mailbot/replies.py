from datetime import date

from contract_tracker.date_engine import CalendarEvent
from contract_tracker.mailbot.invites import build_invite
from contract_tracker.mailbot.mail_sender import OutgoingMail
from contract_tracker.mailbot.mail_source import Thread
from contract_tracker.models import ContractTerms, NoticePeriod

SIGNATURE = "/Avtalsbevakningen"
MONTHS = [
    "januari", "februari", "mars", "april", "maj", "juni",
    "juli", "augusti", "september", "oktober", "november", "december",
]
FIELD_LABELS = {
    "counterparty_name": "motpartens namn",
    "effective_date": "avtalets startdatum",
    "initial_term_months": "avtalstiden",
    "auto_renews": "om avtalet förlängs automatiskt",
    "termination_clause_quote": "uppsägningsklausulen",
    "open_ended": "om avtalet gäller tills vidare",
}


def swedish_date(day: date) -> str:
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def notice_text(notice: NoticePeriod) -> str:
    return f"{notice.value} {'månader' if notice.unit == 'months' else 'dagar'}"


def reply_subject(subject: str) -> str:
    return subject if subject.lower().startswith("re:") else f"Re: {subject}"


def actionable_events(events: list[CalendarEvent]) -> list[CalendarEvent]:
    deadlines = [event for event in events if event.kind in ("deadline", "option_deadline")]
    return deadlines or [event for event in events if event.kind == "end"]


def summary_lines(terms: ContractTerms) -> list[str]:
    lines = [f"- Start: {swedish_date(terms.effective_date)}"]
    if terms.open_ended:
        minimum = f", bindningstid {terms.initial_term_months} månader" if terms.initial_term_months else ""
        lines.append(f"- Avtalstid: tills vidare{minimum}")
    else:
        lines.append(f"- Avtalstid: {terms.initial_term_months} månader")
    if terms.auto_renews:
        lines.append(f"- Förlängning: automatiskt med {terms.renewal_term_months} månader åt gången")
    elif not terms.open_ended:
        lines.append("- Förlängning: ingen automatisk förlängning")
    lines.append(f"- Uppsägningstid: {notice_text(terms.notice_period) if terms.notice_period else 'anges inte'}")
    option = terms.extension_option
    if option is not None and option.notice is not None:
        holder = {"us": "Ni har", "counterparty": f"{terms.counterparty_name} har", "both": "Båda parter har"}
        length = f" med {option.extension_months} månader" if option.extension_months else ""
        lines.append(
            f"- Option: {holder[option.holder]} rätt att förlänga{length}, "
            f"senast {notice_text(option.notice)} före avtalstidens slut"
        )
    return lines


def result_reply(
    thread: Thread, terms: ContractTerms, events: list[CalendarEvent], notes: list[str]
) -> OutgoingMail:
    actionable = actionable_events(events)
    if actionable:
        dates = "\n".join(f"- {swedish_date(event.date)}: {event.title}" for event in actionable)
        dates += "\n\nKalenderinbjudningar kommer i separata mejl. Varje inbjudan har en påminnelse 14 dagar innan."
    else:
        notice = notice_text(terms.notice_period) if terms.notice_period else "avtalad"
        dates = f"Inget datum att bevaka – avtalet kan sägas upp när som helst med {notice} varsel."
    notes_section = "Att notera\n" + "\n".join(f"- {note}" for note in notes) + "\n\n" if notes else ""
    body = (
        f"Hej!\n\nVi har läst avtalet med {terms.counterparty_name}.\n\n"
        "Sammanfattning\n" + "\n".join(summary_lines(terms)) + "\n\n"
        f"Datum att bevaka\n{dates}\n\n"
        f"{notes_section}"
        f"Underlag i avtalet:\n\"{terms.termination_clause_quote}\"\n\n{SIGNATURE}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body, in_reply_to=thread.message_id
    )


def invite_mails(thread: Thread, events: list[CalendarEvent], contract_id: str, bot_address: str) -> list[OutgoingMail]:
    return [
        OutgoingMail(
            to=thread.sender_address,
            subject=f"Kalender: {event.title}",
            body=f"{event.title} – {swedish_date(event.date)}.\nAcceptera inbjudan för att lägga in datumet i kalendern.",
            in_reply_to=thread.message_id,
            invite=build_invite(event, contract_id, bot_address, thread.sender_address),
        )
        for event in actionable_events(events)
    ]


def swedish_reason(reason: str) -> str:
    if reason.startswith("ambiguity reported: "):
        return reason.removeprefix("ambiguity reported: ")
    if reason.startswith("termination_clause_quote not found"):
        return "Citatet ur uppsägningsklausulen kunde inte återfinnas ordagrant i avtalet."
    if reason.startswith("extraction_confidence"):
        return "Vi är inte tillräckligt säkra på tolkningen av avtalet."
    if reason.startswith("first deadline"):
        return "Det första datumet att bevaka har redan passerat."
    if reason.startswith("effective_date") and "years from today" in reason:
        return "Startdatumet verkar orimligt, mer än 10 år från i dag."
    if reason.startswith("notice period is not shorter"):
        return "Uppsägningstiden är lika lång som eller längre än avtalstiden."
    field, _, _ = reason.partition(":")
    if field == "terms":
        return (
            "Avtalets villkor hänger inte ihop: uppgifter om förlängning, uppsägning eller option "
            "saknas eller motsäger varandra."
        )
    return f"Uppgift saknas eller är oklar: {FIELD_LABELS.get(field, field)}."


def review_reply(
    thread: Thread, counterparty: str | None, reasons: list[str], contract_id: int, operator_address: str
) -> OutgoingMail:
    with_counterparty = f" med {counterparty}" if counterparty else ""
    unclear = "\n".join(f"- {swedish_reason(reason)}" for reason in reasons)
    body = (
        f"Hej!\n\nVi har läst avtalet{with_counterparty} men sätter inga datum innan det är klarlagt, "
        "eftersom ett felaktigt datum är värre än inget.\n\n"
        f"Det här behöver klargöras:\n{unclear}\n\n"
        f"Vi återkommer med kalenderinbjudningar när det är klarlagt.\n\n{SIGNATURE}\n\nAvtals-id: ct-{contract_id}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body,
        bcc=operator_address, in_reply_to=thread.message_id,
    )


def received_reply(thread: Thread, contract_id: int, operator_address: str) -> OutgoingMail:
    body = (
        "Hej!\n\nTack, vi har tagit emot avtalet. Under piloten går en person igenom varje svar innan vi skickar det, "
        f"och du får svaret inom två arbetsdagar.\n\n{SIGNATURE}\n\nAvtals-id: ct-{contract_id}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body,
        bcc=operator_address, in_reply_to=thread.message_id,
    )


def unreadable_reply(thread: Thread, reason: str) -> OutgoingMail:
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject),
        body=f"Hej!\n\nVi kunde inte läsa avtalet. {reason}\n\n{SIGNATURE}", in_reply_to=thread.message_id,
    )


def technical_error_reply(thread: Thread, operator_address: str) -> OutgoingMail:
    body = (
        "Hej!\n\nVi fick ett tekniskt fel när vi läste avtalet. "
        f"Vi återkommer så snart vi har tittat på det.\n\n{SIGNATURE}"
    )
    return OutgoingMail(
        to=thread.sender_address, subject=reply_subject(thread.subject), body=body,
        bcc=operator_address, in_reply_to=thread.message_id,
    )
