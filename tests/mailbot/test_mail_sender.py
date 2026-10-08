import smtplib
from email.message import EmailMessage
from typing import Any

from contract_tracker.mailbot.mail_sender import OutgoingMail, SmtpMailSender, build_mime

INVITE = b"BEGIN:VCALENDAR\r\nMETHOD:REQUEST\r\nEND:VCALENDAR\r\n"


def test_plain_reply_has_thread_headers_and_marks_itself_automatic() -> None:
    mail = OutgoingMail(to="anna@kund.se", subject="Re: Avtal", body="Hej!", in_reply_to="<abc@kund.se>")
    message = build_mime(mail, "bot@example.com")
    assert message["From"] == "bot@example.com"
    assert message["To"] == "anna@kund.se"
    assert message["In-Reply-To"] == "<abc@kund.se>"
    assert message["References"] == "<abc@kund.se>"
    assert message["Auto-Submitted"] == "auto-replied"
    body = message.get_body(preferencelist=("plain",))
    assert isinstance(body, EmailMessage) and "Hej!" in body.get_content()


def test_bcc_is_never_written_as_a_header() -> None:
    mail = OutgoingMail(to="anna@kund.se", subject="S", body="B", bcc="operator@example.com")
    assert build_mime(mail, "bot@example.com")["Bcc"] is None


def test_invite_is_sent_as_calendar_request_part() -> None:
    mail = OutgoingMail(to="anna@kund.se", subject="Kalender", body="B", invite=INVITE)
    message = build_mime(mail, "bot@example.com")
    calendar_parts = [part for part in message.walk() if part.get_content_type() == "text/calendar"]
    assert calendar_parts
    assert all(part.get_param("method") == "REQUEST" for part in calendar_parts)


def test_smtp_connection_gives_up_instead_of_hanging(monkeypatch: Any) -> None:
    opened: dict[str, Any] = {}

    def refuse(host: str, port: int, **options: Any) -> None:
        opened.update(options)
        raise OSError("stop before sending")

    monkeypatch.setattr(smtplib, "SMTP_SSL", refuse)
    try:
        SmtpMailSender("bot@example.com", "bot@example.com", "secret").send(OutgoingMail("a@b.se", "s", "b"))
    except OSError:
        pass
    assert opened["timeout"] > 0
