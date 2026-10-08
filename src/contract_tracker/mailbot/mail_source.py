import hashlib
import imaplib
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Any, Protocol

from contract_tracker.mailbot.contract_text import Attachment

IMAP_HOST = "imap.gmail.com"
LOOKBACK_DAYS = 7
# Without a timeout a connection that dies mid-read, after sleep or a network change, blocks the bot and its lock forever.
NETWORK_TIMEOUT_SECONDS = 60
# Loop-prevention headers, plus the Authentication-Results line; message[name] returns the topmost, which is Gmail's.
KEPT_HEADERS = ("auto-submitted", "precedence", "x-autoreply", "x-autorespond", "authentication-results")
NO_MESSAGE_ID_SUFFIX = "@no-message-id>"
UID_IN_FETCH = re.compile(rb"UID (\d+)")
ENVELOPE_FIELDS = "(UID BODY.PEEK[HEADER.FIELDS (MESSAGE-ID FROM)])"
FULL_MAIL = "(UID BODY.PEEK[])"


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


# Takes a mail's Message-ID and lowercased sender address, and says whether its full content is worth downloading.
WantedMail = Callable[[str, str], bool]


class MailSource(Protocol):
    def fetch_new(self, wanted: WantedMail) -> list[IncomingMail]: ...


def connect_to_gmail() -> imaplib.IMAP4:
    return imaplib.IMAP4_SSL(IMAP_HOST, timeout=NETWORK_TIMEOUT_SECONDS)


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
        headers={name: str(message[name]) for name in KEPT_HEADERS if message[name] is not None},
        attachments=[attachment_of(part) for part in message.iter_attachments() if isinstance(part, EmailMessage)],
    )


def attachment_of(part: EmailMessage) -> Attachment:
    payload = part.get_payload(decode=True)
    return Attachment(part.get_filename() or "bilaga", payload if isinstance(payload, bytes) else b"")


def envelopes(fetched: list[Any]) -> list[tuple[str, str, str]]:
    found = []
    for item in fetched:
        if not isinstance(item, tuple):
            continue
        uid = UID_IN_FETCH.search(item[0])
        headers = message_from_bytes(item[1], policy=policy.default)
        if uid:
            sender = parseaddr(str(headers["From"] or ""))[1].lower()
            found.append((uid.group(1).decode(), str(headers["Message-ID"] or ""), sender))
    return found


class ImapMailSource:
    def __init__(
        self, address: str, password: str, folder: str, connect: Callable[[], imaplib.IMAP4] = connect_to_gmail
    ) -> None:
        self.address = address
        self.password = password
        self.folder = folder
        self.connect = connect

    def fetch_new(self, wanted: WantedMail) -> list[IncomingMail]:
        # Every poll re-reads the last week's headers, but downloads a mail only while it is still wanted: Gmail caps
        # IMAP downloads at 2,500 MB a day, which re-fetching attachments every minute would pass with one contract.
        # BODY.PEEK leaves Gmail's read flags alone.
        since = (date.today() - timedelta(days=LOOKBACK_DAYS)).strftime("%d-%b-%Y")
        with self.connect() as imap:
            imap.login(self.address, self.password)
            imap.select(f'"{self.folder}"', readonly=True)
            _, data = imap.uid("SEARCH", "SINCE", since)
            uids = data[0].decode().split() if data and isinstance(data[0], bytes) else []
            if not uids:
                return []
            _, fetched = imap.uid("FETCH", ",".join(uids), ENVELOPE_FIELDS)
            mails = []
            for uid, message_id, sender in envelopes(fetched):
                if not wanted(message_id, sender):
                    continue
                _, parts = imap.uid("FETCH", uid, FULL_MAIL)
                raw = parts[0][1] if parts and isinstance(parts[0], tuple) else None
                if isinstance(raw, bytes):
                    mails.append(parse_incoming(raw))
            return mails
