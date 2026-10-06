import hashlib
import imaplib
from dataclasses import dataclass
from datetime import date, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Protocol

from contract_tracker.mailbot.contract_text import Attachment

IMAP_HOST = "imap.gmail.com"
LOOKBACK_DAYS = 7
LOOP_HEADERS = ("auto-submitted", "precedence", "x-autoreply", "x-autorespond")
NO_MESSAGE_ID_SUFFIX = "@no-message-id>"


@dataclass(frozen=True)
class Thread:
    message_id: str
    sender_address: str
    subject: str


@dataclass(frozen=True)
class IncomingMail:
    message_id: str
    sender_address: str
    sender_name: str
    subject: str
    body_text: str
    headers: dict[str, str]
    attachments: list[Attachment]

    def thread(self) -> Thread:
        return Thread(self.message_id, self.sender_address, self.subject)


class MailSource(Protocol):
    def fetch_new(self) -> list[IncomingMail]: ...


def parse_incoming(raw: bytes) -> IncomingMail:
    message = message_from_bytes(raw, policy=policy.default)
    assert isinstance(message, EmailMessage)
    sender_name, sender_address = parseaddr(str(message["From"] or ""))
    body = message.get_body(preferencelist=("plain",))
    message_id = str(message["Message-ID"] or "") or f"<{hashlib.sha256(raw).hexdigest()}{NO_MESSAGE_ID_SUFFIX}"
    return IncomingMail(
        message_id=message_id,
        sender_address=sender_address.lower(),
        sender_name=sender_name,
        subject=str(message["Subject"] or ""),
        body_text=body.get_content() if isinstance(body, EmailMessage) else "",
        headers={name: str(message[name]) for name in LOOP_HEADERS if message[name] is not None},
        attachments=[attachment_of(part) for part in message.iter_attachments() if isinstance(part, EmailMessage)],
    )


def attachment_of(part: EmailMessage) -> Attachment:
    payload = part.get_payload(decode=True)
    return Attachment(part.get_filename() or "bilaga", payload if isinstance(payload, bytes) else b"")


class ImapMailSource:
    def __init__(self, address: str, password: str, folder: str) -> None:
        self.address = address
        self.password = password
        self.folder = folder

    def fetch_new(self) -> list[IncomingMail]:
        # Re-reads the last week every poll; the store decides what is new. BODY.PEEK leaves Gmail's read flags alone.
        since = (date.today() - timedelta(days=LOOKBACK_DAYS)).strftime("%d-%b-%Y")
        with imaplib.IMAP4_SSL(IMAP_HOST) as imap:
            imap.login(self.address, self.password)
            imap.select(f'"{self.folder}"', readonly=True)
            _, data = imap.search(None, "SINCE", since)
            mails = []
            for number in data[0].split():
                _, parts = imap.fetch(number.decode(), "(BODY.PEEK[])")
                raw = parts[0][1] if parts and isinstance(parts[0], tuple) else None
                if isinstance(raw, bytes):
                    mails.append(parse_incoming(raw))
            return mails
