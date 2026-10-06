import builtins
import imaplib
from typing import Any, cast

import pytest

from contract_tracker.mailbot.mail_archive import ImapMailArchive, conversation_criteria, special_folder

SWEDISH_FOLDERS = [
    b'(\\HasNoChildren) "/" "INBOX"',
    b'(\\All \\HasNoChildren) "/" "[Gmail]/Alla mail"',
    b'(\\HasNoChildren \\Trash) "/" "[Gmail]/Papperskorgen"',
]
ALL_MAIL = '"[Gmail]/Alla mail"'
TRASH = '"[Gmail]/Papperskorgen"'
CONVERSATION = "<abc@kund.se>"

CUSTOMER_MAIL = b"Message-ID: <abc@kund.se>\r\nFrom: Anna <anna@kund.se>\r\n\r\n"
BOT_REPLY = b"Message-ID: <r1@bot>\r\nIn-Reply-To: <abc@kund.se>\r\nFrom: Bot <bot@example.com>\r\n\r\n"
CUSTOMER_FOLLOW_UP = b"Message-ID: <new@kund.se>\r\nIn-Reply-To: <abc@kund.se>\r\nFrom: anna@kund.se\r\n\r\n"
LOOKALIKE = b"Message-ID: <abc@kund.se.other>\r\nFrom: someone@else.se\r\n\r\n"


class FakeImap:
    def __init__(self, folders: dict[str, dict[str, bytes]], refuse: str | None = None) -> None:
        self.folders = folders
        self.refuse = refuse
        self.selected = ""
        self.calls: builtins.list[tuple[str, ...]] = []

    def __enter__(self) -> "FakeImap":
        return self

    def __exit__(self, *exception: object) -> None:
        return None

    def login(self, user: str, password: str) -> tuple[str, builtins.list[bytes]]:
        self.calls.append(("login", user))
        return "OK", [b""]

    def list(self) -> tuple[str, builtins.list[bytes]]:
        return "OK", SWEDISH_FOLDERS

    def select(self, mailbox: str, readonly: bool = False) -> tuple[str, builtins.list[bytes]]:
        self.selected = mailbox
        self.calls.append(("select", mailbox))
        return "OK", [b"1"]

    def uid(self, command: str, *arguments: str) -> tuple[str, builtins.list[Any]]:
        self.calls.append((command, *arguments))
        if command == self.refuse:
            return "NO", [b"refused"]
        messages = self.folders.get(self.selected, {})
        if command == "SEARCH":
            return "OK", [" ".join(messages).encode()]
        if command == "FETCH":
            fetched: builtins.list[Any] = []
            for uid in arguments[0].split(","):
                fetched += [(f"{uid} (UID {uid} BODY[] {{1}}".encode(), messages[uid]), b")"]
            return "OK", fetched
        return "OK", [b""]


def archive_with(fake: FakeImap) -> ImapMailArchive:
    return ImapMailArchive("bot@example.com", "secret", "bot@example.com", connect=lambda: cast(imaplib.IMAP4, fake))


def commands(fake: FakeImap) -> builtins.list[tuple[str, ...]]:
    return [call for call in fake.calls if call[0] in ("select", "MOVE", "STORE", "EXPUNGE")]


def test_special_folders_are_found_by_flag_not_by_name() -> None:
    assert special_folder(SWEDISH_FOLDERS, "\\All") == "[Gmail]/Alla mail"
    assert special_folder(SWEDISH_FOLDERS, "\\Trash") == "[Gmail]/Papperskorgen"


def test_missing_special_folder_is_an_error() -> None:
    with pytest.raises(LookupError):
        special_folder([b'(\\HasNoChildren) "/" "INBOX"'], "\\Trash")


def test_search_looks_for_the_mail_and_direct_replies_to_it() -> None:
    assert conversation_criteria(CONVERSATION) == (
        "OR", "HEADER", "Message-ID", '"<abc@kund.se>"', "HEADER", "In-Reply-To", '"<abc@kund.se>"',
    )


def test_only_the_customer_mail_and_the_bot_replies_are_deleted() -> None:
    fake = FakeImap({
        ALL_MAIL: {"11": CUSTOMER_MAIL, "12": BOT_REPLY, "13": CUSTOMER_FOLLOW_UP, "14": LOOKALIKE},
        TRASH: {"7": CUSTOMER_MAIL, "8": BOT_REPLY, "9": LOOKALIKE},
    })
    assert archive_with(fake).delete_conversation(CONVERSATION) == 2
    assert commands(fake) == [
        ("select", ALL_MAIL),
        ("MOVE", "11,12", TRASH),
        ("select", TRASH),
        ("STORE", "7,8", "+FLAGS", "(\\Deleted)"),
        ("EXPUNGE", "7,8"),
    ]


def test_nothing_found_deletes_nothing() -> None:
    fake = FakeImap({})
    assert archive_with(fake).delete_conversation("<gone@kund.se>") == 0
    assert not any(call[0] in ("MOVE", "STORE", "EXPUNGE") for call in fake.calls)


def test_a_refused_move_raises_instead_of_reporting_success() -> None:
    fake = FakeImap({ALL_MAIL: {"11": CUSTOMER_MAIL}}, refuse="MOVE")
    with pytest.raises(imaplib.IMAP4.error):
        archive_with(fake).delete_conversation(CONVERSATION)
    assert not any(call[0] in ("STORE", "EXPUNGE") for call in fake.calls)


def test_replies_sent_from_the_login_account_count_as_the_bot() -> None:
    reply_from_login = b"Message-ID: <r2@bot>\r\nIn-Reply-To: <abc@kund.se>\r\nFrom: login@example.com\r\n\r\n"
    fake = FakeImap({
        ALL_MAIL: {"11": CUSTOMER_MAIL, "12": reply_from_login},
        TRASH: {"7": CUSTOMER_MAIL, "8": reply_from_login},
    })
    archive = ImapMailArchive("login@example.com", "secret", "bot@example.com", connect=lambda: cast(imaplib.IMAP4, fake))
    assert archive.delete_conversation(CONVERSATION) == 2


def test_mail_missing_from_trash_after_the_move_raises_before_expunging() -> None:
    fake = FakeImap({ALL_MAIL: {"11": CUSTOMER_MAIL, "12": BOT_REPLY}, TRASH: {"7": CUSTOMER_MAIL}})
    with pytest.raises(imaplib.IMAP4.error):
        archive_with(fake).delete_conversation(CONVERSATION)
    assert not any(call[0] in ("STORE", "EXPUNGE") for call in fake.calls)


def test_a_retry_finishes_mail_left_in_trash() -> None:
    fake = FakeImap({TRASH: {"7": CUSTOMER_MAIL, "8": BOT_REPLY}})
    assert archive_with(fake).delete_conversation(CONVERSATION) == 2


def test_counting_a_conversation_only_reads() -> None:
    fake = FakeImap({ALL_MAIL: {"11": CUSTOMER_MAIL, "12": BOT_REPLY, "13": CUSTOMER_FOLLOW_UP}})
    assert archive_with(fake).count_conversation(CONVERSATION) == 2
    assert not any(call[0] in ("MOVE", "STORE", "EXPUNGE") for call in fake.calls)
