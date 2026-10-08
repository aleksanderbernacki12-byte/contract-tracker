import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from contract_tracker.mailbot.mail_source import NETWORK_TIMEOUT_SECONDS

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465


@dataclass(frozen=True)
class OutgoingMail:
    to: str
    subject: str
    body: str
    bcc: str | None = None
    in_reply_to: str | None = None
    invite: bytes | None = None


class MailSender(Protocol):
    def send(self, mail: OutgoingMail) -> None: ...


def build_mime(mail: OutgoingMail, sender_address: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = sender_address
    message["To"] = mail.to
    message["Subject"] = mail.subject
    # RFC 3834: tells other robots not to auto-reply to us, which prevents mail loops.
    message["Auto-Submitted"] = "auto-replied"
    if mail.in_reply_to:
        message["In-Reply-To"] = mail.in_reply_to
        message["References"] = mail.in_reply_to
    message.set_content(mail.body)
    if mail.invite is not None:
        # Inline part for Gmail's Accept buttons, attachment for Outlook.
        message.add_alternative(mail.invite.decode("utf-8"), subtype="calendar", params={"method": "REQUEST"})
        message.add_attachment(
            mail.invite, maintype="text", subtype="calendar", filename="invite.ics", params={"method": "REQUEST"}
        )
    return message


class SmtpMailSender:
    def __init__(self, address: str, login_address: str, password: str) -> None:
        self.address = address
        self.login_address = login_address
        self.password = password

    def send(self, mail: OutgoingMail) -> None:
        recipients = [mail.to] + ([mail.bcc] if mail.bcc else [])
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=NETWORK_TIMEOUT_SECONDS) as smtp:
            smtp.login(self.login_address, self.password)
            smtp.send_message(build_mime(mail, self.address), to_addrs=recipients)
