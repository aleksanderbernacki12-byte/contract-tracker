import imaplib
import re
from collections.abc import Callable
from typing import Protocol

from contract_tracker.mailbot.mail_source import IMAP_HOST

LIST_LINE = re.compile(r'\((?P<flags>[^)]*)\) "(?P<delimiter>[^"]*)" (?P<name>.+)')


class MailArchive(Protocol):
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
    return ("OR", "HEADER", "Message-ID", quoted(message_id), "HEADER", "References", quoted(message_id))


def search_uids(imap: imaplib.IMAP4, criteria: tuple[str, ...]) -> list[str]:
    _, data = imap.uid("SEARCH", *criteria)
    found = data[0] if data else b""
    return found.decode().split() if isinstance(found, bytes) else []


def connect_to_gmail() -> imaplib.IMAP4:
    return imaplib.IMAP4_SSL(IMAP_HOST)


class ImapMailArchive:
    def __init__(self, address: str, password: str, connect: Callable[[], imaplib.IMAP4] = connect_to_gmail) -> None:
        self.address = address
        self.password = password
        self.connect = connect

    def delete_conversation(self, message_id: str) -> int:
        criteria = conversation_criteria(message_id)
        with self.connect() as imap:
            imap.login(self.address, self.password)
            _, listing = imap.list()
            folders = [line for line in listing if isinstance(line, bytes)]
            all_mail = quoted(special_folder(folders, "\\All"))
            trash = quoted(special_folder(folders, "\\Trash"))
            # Expunging from a label only removes the label in Gmail; mail is gone for good only once expunged from Trash.
            imap.select(all_mail)
            found = search_uids(imap, criteria)
            if found:
                imap.uid("MOVE", ",".join(found), trash)
            imap.select(trash)
            trashed = search_uids(imap, criteria)
            if trashed:
                imap.uid("STORE", ",".join(trashed), "+FLAGS", "(\\Deleted)")
                imap.expunge()
            return len(found)
