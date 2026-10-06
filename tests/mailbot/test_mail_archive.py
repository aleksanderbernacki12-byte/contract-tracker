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


class FakeImap:
    def __init__(self, uids_by_folder: dict[str, bytes]) -> None:
        self.uids_by_folder = uids_by_folder
        self.selected = ""
        self.calls: list[tuple[str, ...]] = []

    def __enter__(self) -> "FakeImap":
        return self

    def __exit__(self, *exception: object) -> None:
        return None

    def login(self, user: str, password: str) -> tuple[str, list[bytes]]:
        self.calls.append(("login", user))
        return "OK", [b""]

    def list(self) -> tuple[str, list[bytes]]:
        return "OK", SWEDISH_FOLDERS

    def select(self, mailbox: str) -> tuple[str, builtins.list[bytes]]:
        self.selected = mailbox
        self.calls.append(("select", mailbox))
        return "OK", [b"1"]

    def uid(self, command: str, *arguments: str) -> tuple[str, builtins.list[Any]]:
        self.calls.append((command, *arguments))
        if command == "SEARCH":
            return "OK", [self.uids_by_folder.get(self.selected, b"")]
        return "OK", [b""]

    def expunge(self) -> tuple[str, builtins.list[bytes]]:
        self.calls.append(("expunge",))
        return "OK", [b""]


def archive_with(fake: FakeImap) -> ImapMailArchive:
    return ImapMailArchive("bot@example.com", "secret", connect=lambda: cast(imaplib.IMAP4, fake))


def test_special_folders_are_found_by_flag_not_by_name() -> None:
    assert special_folder(SWEDISH_FOLDERS, "\\All") == "[Gmail]/Alla mail"
    assert special_folder(SWEDISH_FOLDERS, "\\Trash") == "[Gmail]/Papperskorgen"


def test_missing_special_folder_is_an_error() -> None:
    with pytest.raises(LookupError):
        special_folder([b'(\\HasNoChildren) "/" "INBOX"'], "\\Trash")


def test_conversation_is_the_mail_and_everything_that_references_it() -> None:
    assert conversation_criteria("<abc@kund.se>") == (
        "OR", "HEADER", "Message-ID", '"<abc@kund.se>"', "HEADER", "References", '"<abc@kund.se>"',
    )


def test_conversation_is_moved_to_trash_and_expunged_there() -> None:
    fake = FakeImap({'"[Gmail]/Alla mail"': b"11 12 13", '"[Gmail]/Papperskorgen"': b"7 8 9"})
    assert archive_with(fake).delete_conversation("<abc@kund.se>") == 3
    criteria = conversation_criteria("<abc@kund.se>")
    assert fake.calls == [
        ("login", "bot@example.com"),
        ("select", '"[Gmail]/Alla mail"'),
        ("SEARCH", *criteria),
        ("MOVE", "11,12,13", '"[Gmail]/Papperskorgen"'),
        ("select", '"[Gmail]/Papperskorgen"'),
        ("SEARCH", *criteria),
        ("STORE", "7,8,9", "+FLAGS", "(\\Deleted)"),
        ("expunge",),
    ]


def test_nothing_found_deletes_nothing() -> None:
    fake = FakeImap({})
    assert archive_with(fake).delete_conversation("<gone@kund.se>") == 0
    assert not any(call[0] in ("MOVE", "STORE", "expunge") for call in fake.calls)
