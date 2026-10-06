import imaplib
import re
from collections.abc import Callable
from email import message_from_bytes, policy
from email.message import Message
from email.utils import parseaddr
from typing import Any, Protocol

from contract_tracker.mailbot.mail_source import IMAP_HOST

LIST_LINE = re.compile(r'\((?P<flags>[^)]*)\) "(?P<delimiter>[^"]*)" (?P<name>.+)')
UID_IN_FETCH = re.compile(rb"UID (\d+)")
HEADER_FIELDS = "(UID BODY.PEEK[HEADER.FIELDS (MESSAGE-ID IN-REPLY-TO FROM)])"


class MailArchive(Protocol):
    def count_conversation(self, message_id: str) -> int: ...

    def delete_conversation(self, message_id: str) -> int: ...


def special_folder(list_lines: list[bytes], flag: str) -> str:
    for line in list_lines:
        match = LIST_LINE.match(line.decode())
        if match and flag in match["flags"].split():
            return match["name"].strip('"')
    raise LookupError(f"the mailbox has no folder flagged {flag}")


def quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def conversation_criteria(message_id: str) -> tuple[str, ...]:
    return ("OR", "HEADER", "Message-ID", quoted(message_id), "HEADER", "In-Reply-To", quoted(message_id))


def belongs_to_conversation(headers: Message, message_id: str, bot_addresses: set[str]) -> bool:
    # Only the customer's mail and the bot's own replies: a customer's later reply in the thread is its own
    # conversation with its own retention, and Gmail's header search is not an exact match.
    own_id = str(headers["Message-ID"] or "").strip()
    replying_to = str(headers["In-Reply-To"] or "").strip()
    sender = parseaddr(str(headers["From"] or ""))[1].lower()
    return own_id == message_id or (replying_to == message_id and sender in bot_addresses)


def checked(result: tuple[str, list[Any]], action: str) -> list[Any]:
    status, data = result
    if status != "OK":
        raise imaplib.IMAP4.error(f"{action} failed: {data!r}")
    return data


def connect_to_gmail() -> imaplib.IMAP4:
    return imaplib.IMAP4_SSL(IMAP_HOST)


class ImapMailArchive:
    def __init__(
        self, address: str, password: str, bot_address: str, connect: Callable[[], imaplib.IMAP4] = connect_to_gmail
    ) -> None:
        self.address = address
        self.password = password
        # The bot sends as bot_address, but Gmail may rewrite From to the account it logs in as.
        self.bot_addresses = {bot_address.lower(), address.lower()}
        self.connect = connect

    def count_conversation(self, message_id: str) -> int:
        with self.connect() as imap:
            all_mail, _ = self.special_folders(imap)
            checked(imap.select(all_mail, readonly=True), "select All Mail")
            return len(self.conversation_uids(imap, message_id.strip()))

    def delete_conversation(self, message_id: str) -> int:
        message_id = message_id.strip()
        with self.connect() as imap:
            all_mail, trash = self.special_folders(imap)
            # Expunging from a label only removes the label in Gmail; mail is gone for good only once expunged from Trash.
            checked(imap.select(all_mail), "select All Mail")
            found = self.conversation_uids(imap, message_id)
            if found:
                checked(imap.uid("MOVE", ",".join(found), trash), "move to Trash")
            checked(imap.select(trash), "select Trash")
            trashed = self.conversation_uids(imap, message_id)
            if len(trashed) < len(found):
                raise imaplib.IMAP4.error(f"moved {len(found)} mail(s) but found {len(trashed)} in Trash")
            if trashed:
                uids = ",".join(trashed)
                checked(imap.uid("STORE", uids, "+FLAGS", "(\\Deleted)"), "flag as deleted")
                checked(imap.uid("EXPUNGE", uids), "expunge")
            return len(trashed)

    def special_folders(self, imap: imaplib.IMAP4) -> tuple[str, str]:
        checked(imap.login(self.address, self.password), "login")
        folders = [line for line in checked(imap.list(), "list") if isinstance(line, bytes)]
        return quoted(special_folder(folders, "\\All")), quoted(special_folder(folders, "\\Trash"))

    def conversation_uids(self, imap: imaplib.IMAP4, message_id: str) -> list[str]:
        searched = checked(imap.uid("SEARCH", *conversation_criteria(message_id)), "search")
        found = searched[0] if searched else b""
        candidates = found.decode().split() if isinstance(found, bytes) else []
        if not candidates:
            return []
        fetched = checked(imap.uid("FETCH", ",".join(candidates), HEADER_FIELDS), "fetch headers")
        confirmed = []
        for item in fetched:
            if not isinstance(item, tuple):
                continue
            uid = UID_IN_FETCH.search(item[0])
            headers = message_from_bytes(item[1], policy=policy.default)
            if uid and belongs_to_conversation(headers, message_id, self.bot_addresses):
                confirmed.append(uid.group(1).decode())
        return confirmed
