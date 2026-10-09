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
from contract_tracker.mailbot.store import Store

IMAP_HOST = "imap.gmail.com"
LOOKBACK_DAYS = 7
# Each mail can take a model call, and the poll holds the lock; a backlog is worked off over several polls.
MAX_DOWNLOADS_PER_POLL = 10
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


def checked(result: tuple[str, list[Any]], action: str) -> list[Any]:
    status, data = result
    if status != "OK":
        raise imaplib.IMAP4.error(f"{action} failed: {data!r}")
    return data


def connect_to_gmail() -> imaplib.IMAP4:
    return imaplib.IMAP4_SSL(IMAP_HOST, timeout=NETWORK_TIMEOUT_SECONDS)


def parse_incoming(raw: bytes, fallback_message_id: str) -> IncomingMail:
    message = message_from_bytes(raw, policy=policy.default)
    assert isinstance(message, EmailMessage)
    sender_name, sender_address = parseaddr(str(message["From"] or ""))
    body = message.get_body(preferencelist=("plain",))
    return IncomingMail(
        message_id=str(message["Message-ID"] or "") or fallback_message_id,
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


def fallback_message_id(uid_validity: str, uid: int) -> str:
    return f"<{uid_validity}.{uid}{NO_MESSAGE_ID_SUFFIX}"


def envelopes(fetched: list[Any]) -> list[tuple[int, str, str]]:
    found = []
    for item in fetched:
        if not isinstance(item, tuple):
            continue
        uid = UID_IN_FETCH.search(item[0])
        headers = message_from_bytes(item[1], policy=policy.default)
        if uid:
            sender = parseaddr(str(headers["From"] or ""))[1].lower()
            found.append((int(uid.group(1)), str(headers["Message-ID"] or ""), sender))
    return sorted(found)


class ImapMailSource:
    def __init__(
        self,
        address: str,
        password: str,
        folder: str,
        store: Store,
        connect: Callable[[], imaplib.IMAP4] = connect_to_gmail,
    ) -> None:
        self.address = address
        self.password = password
        self.folder = folder
        self.store = store
        self.connect = connect

    def fetch_new(self, wanted: WantedMail) -> list[IncomingMail]:
        # Every poll re-reads headers from the oldest mail still wanted, so a mail is never lost to a long outage, but
        # downloads a mail only while it is still wanted: Gmail caps IMAP downloads at 2,500 MB a day, which
        # re-fetching attachments every minute would pass with one contract. BODY.PEEK leaves read flags alone.
        with self.connect() as imap:
            imap.login(self.address, self.password)
            imap.select(f'"{self.folder}"', readonly=True)
            _, validity_data = imap.response("UIDVALIDITY")
            uid_validity = validity_data[0].decode() if validity_data and isinstance(validity_data[0], bytes) else ""
            cursor = self.store.mailbox_cursor(self.folder)
            # imaplib raises only on BAD; a NO must not read as an empty inbox, or the position skips unread mail.
            if cursor is not None and cursor[0] == uid_validity:
                first_uid = cursor[1]
                data = checked(imap.uid("SEARCH", "UID", f"{first_uid}:*"), "SEARCH")
            else:
                # First poll, or Gmail renumbered the folder so the saved position means nothing.
                first_uid = 0
                since = (date.today() - timedelta(days=LOOKBACK_DAYS)).strftime("%d-%b-%Y")
                data = checked(imap.uid("SEARCH", "SINCE", since), "SEARCH")
            found = data[0].decode().split() if data and isinstance(data[0], bytes) else []
            uids = [uid for uid in found if int(uid) >= first_uid]
            if not uids:
                return []
            listed = envelopes(checked(imap.uid("FETCH", ",".join(uids), ENVELOPE_FIELDS), "FETCH headers"))
            # A mail without Message-ID gets one from its place in the folder, so listing and download agree on it.
            wanted_uids = [
                uid
                for uid, message_id, sender in listed
                if wanted(message_id or fallback_message_id(uid_validity, uid), sender)
            ]
            unseen = {int(uid) for uid in uids} - {uid for uid, _, _ in listed}
            held_back = [*wanted_uids, *unseen]
            next_uid = min(held_back) if held_back else max(int(uid) for uid in uids) + 1
            self.store.save_mailbox_cursor(self.folder, uid_validity, next_uid)
            mails = []
            for uid in wanted_uids[:MAX_DOWNLOADS_PER_POLL]:
                _, parts = imap.uid("FETCH", str(uid), FULL_MAIL)
                raw = parts[0][1] if parts and isinstance(parts[0], tuple) else None
                if isinstance(raw, bytes):
                    mails.append(parse_incoming(raw, fallback_message_id(uid_validity, uid)))
            return mails
