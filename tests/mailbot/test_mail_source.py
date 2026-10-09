import imaplib
from email.message import EmailMessage
from pathlib import Path
from typing import Any, cast

import pytest

from contract_tracker.mailbot.mail_source import (
    MAX_DOWNLOADS_PER_POLL,
    NO_MESSAGE_ID_SUFFIX,
    ImapMailSource,
    Thread,
    parse_incoming,
)
from contract_tracker.mailbot.store import Store


def raw_mail(**headers: str) -> bytes:
    message = EmailMessage()
    message["From"] = "Anna Svensson <anna@kund.se>"
    message["To"] = "bot@example.com"
    message["Subject"] = "Fwd: Avtal städ"
    message["Message-ID"] = "<abc@kund.se>"
    for name, value in headers.items():
        message[name.replace("_", "-")] = value
    message.set_content("Hej, se bifogat.\n\nMvh Anna\nExempelgården")
    message.add_attachment("Avtalstid 36 månader".encode(), maintype="text", subtype="plain", filename="avtal.txt")
    return message.as_bytes()


def test_parse_reads_sender_subject_body_and_attachments() -> None:
    mail = parse_incoming(raw_mail(), "<fallback@no-message-id>")
    assert mail.message_id == "<abc@kund.se>"
    assert mail.sender_address == "anna@kund.se"
    assert mail.sender_name == "Anna Svensson"
    assert "Mvh Anna" in mail.body_text
    [attachment] = mail.attachments
    assert attachment.filename == "avtal.txt"
    assert attachment.content.decode() == "Avtalstid 36 månader"


def test_parse_keeps_loop_relevant_headers_lowercased() -> None:
    mail = parse_incoming(raw_mail(Auto_Submitted="auto-replied"), "<fallback@no-message-id>")
    assert mail.headers["auto-submitted"] == "auto-replied"


def test_thread_points_back_to_original_mail() -> None:
    assert parse_incoming(raw_mail(), "<fallback@no-message-id>").thread() == Thread("<abc@kund.se>", "anna@kund.se", "Fwd: Avtal städ")


class FakeImap:
    def __init__(self, messages: dict[str, bytes], uid_validity: str = "7") -> None:
        self.messages = messages
        self.uid_validity = uid_validity
        self.fetches: list[tuple[str, str]] = []
        self.searches: list[tuple[str, ...]] = []
        self.header_status = "OK"
        self.hidden_from_headers: set[str] = set()

    def __enter__(self) -> "FakeImap":
        return self

    def __exit__(self, *exception: object) -> None:
        return None

    def login(self, user: str, password: str) -> tuple[str, list[bytes]]:
        return "OK", [b""]

    def select(self, mailbox: str, readonly: bool = False) -> tuple[str, list[bytes]]:
        return "OK", [b"1"]

    def response(self, code: str) -> tuple[str, list[bytes]]:
        return code, [self.uid_validity.encode()]

    def uid(self, command: str, *arguments: str) -> tuple[str, list[Any]]:
        if command == "SEARCH":
            self.searches.append(arguments)
            if arguments[0] == "SINCE":
                return "OK", [" ".join(self.messages).encode()]
            first = int(arguments[1].removesuffix(":*"))
            # Like a real server, `n:*` past the last UID still returns the last message.
            found = [uid for uid in self.messages if int(uid) >= first] or [max(self.messages, key=int)]
            return "OK", [" ".join(found).encode()]
        uids, spec = arguments
        self.fetches.append((uids, spec))
        if "HEADER.FIELDS" in spec and self.header_status != "OK":
            return self.header_status, [b"[UNAVAILABLE] Temporary failure"]
        fetched: list[Any] = []
        for uid in uids.split(","):
            if "HEADER.FIELDS" in spec and uid in self.hidden_from_headers:
                continue
            fetched += [(f"{uid} (UID {uid} BODY[] {{1}}".encode(), self.messages[uid]), b")"]
        return "OK", fetched


def mail_with_id(number: int) -> bytes:
    return raw_mail().replace(b"<abc@kund.se>", f"<{number}@kund.se>".encode())


def source_for(fake: FakeImap, tmp_path: Path) -> ImapMailSource:
    store = Store(tmp_path / "db.sqlite3")
    return ImapMailSource("bot@example.com", "secret", "Avtal", store, connect=lambda: cast(imaplib.IMAP4, fake))


def test_only_new_mail_from_wanted_senders_is_downloaded(tmp_path: Path) -> None:
    answered = raw_mail()
    new = raw_mail().replace(b"<abc@kund.se>", b"<new@kund.se>")
    stranger = raw_mail().replace(b"<abc@kund.se>", b"<spam@x.se>").replace(b"anna@kund.se", b"spam@x.se")
    fake = FakeImap({"1": answered, "2": new, "3": stranger})
    source = source_for(fake, tmp_path)

    mails = source.fetch_new(lambda message_id, sender: message_id != "<abc@kund.se>" and sender == "anna@kund.se")

    assert [mail.message_id for mail in mails] == ["<new@kund.se>"]
    full_downloads = [uids for uids, spec in fake.fetches if "HEADER.FIELDS" not in spec]
    assert full_downloads == ["2"]


def test_parse_keeps_only_the_topmost_authentication_results() -> None:
    raw = b"Authentication-Results: mx.google.com; dmarc=pass header.from=kund.se\r\n" + raw_mail(
        Authentication_Results="evil.example; dmarc=pass header.from=kund.se"
    )
    assert parse_incoming(raw, "<fallback@no-message-id>").headers["authentication-results"].startswith("mx.google.com")


def test_gmail_connections_give_up_instead_of_hanging(monkeypatch: Any) -> None:
    opened: dict[str, Any] = {}
    monkeypatch.setattr(imaplib, "IMAP4_SSL", lambda host, **options: opened.update(options))
    from contract_tracker.mailbot.mail_source import connect_to_gmail

    connect_to_gmail()
    assert opened["timeout"] > 0


def test_later_polls_start_at_the_oldest_mail_still_wanted(tmp_path: Path) -> None:
    fake = FakeImap({"1": mail_with_id(1), "2": mail_with_id(2), "3": mail_with_id(3)})
    source = source_for(fake, tmp_path)
    source.fetch_new(lambda message_id, sender: message_id == "<2@kund.se>")
    source.fetch_new(lambda message_id, sender: False)
    source.fetch_new(lambda message_id, sender: False)
    assert fake.searches[1:] == [("UID", "2:*"), ("UID", "4:*")]


def test_a_backlog_is_downloaded_a_batch_at_a_time_oldest_first(tmp_path: Path) -> None:
    count = MAX_DOWNLOADS_PER_POLL + 2
    fake = FakeImap({str(number): mail_with_id(number) for number in range(1, count + 1)})
    source = source_for(fake, tmp_path)
    handled: set[str] = set()
    first = source.fetch_new(lambda message_id, sender: message_id not in handled)
    handled.update(mail.message_id for mail in first)
    second = source.fetch_new(lambda message_id, sender: message_id not in handled)
    assert [mail.message_id for mail in first] == [f"<{number}@kund.se>" for number in range(1, MAX_DOWNLOADS_PER_POLL + 1)]
    assert [mail.message_id for mail in second] == [f"<{number}@kund.se>" for number in range(MAX_DOWNLOADS_PER_POLL + 1, count + 1)]


def test_a_renumbered_folder_falls_back_to_the_last_week(tmp_path: Path) -> None:
    fake = FakeImap({"1": mail_with_id(1)})
    source = source_for(fake, tmp_path)
    source.fetch_new(lambda message_id, sender: False)
    fake.uid_validity = "8"
    source.fetch_new(lambda message_id, sender: False)
    assert [search[0] for search in fake.searches] == ["SINCE", "SINCE"]


def test_a_mail_without_message_id_has_the_same_id_when_listed_and_downloaded(tmp_path: Path) -> None:
    without_id = raw_mail().replace(b"Message-ID: <abc@kund.se>\n", b"")
    assert b"Message-ID" not in without_id
    fake = FakeImap({"5": without_id})
    listed: list[str] = []

    def wanted(message_id: str, sender: str) -> bool:
        listed.append(message_id)
        return True

    mails = source_for(fake, tmp_path).fetch_new(wanted)
    assert [mail.message_id for mail in mails] == listed
    assert listed[0].endswith(NO_MESSAGE_ID_SUFFIX)


def test_a_failed_header_fetch_raises_and_keeps_the_position(tmp_path: Path) -> None:
    fake = FakeImap({"1": mail_with_id(1), "2": mail_with_id(2)})
    source = source_for(fake, tmp_path)
    source.fetch_new(lambda message_id, sender: True)
    fake.header_status = "NO"
    with pytest.raises(imaplib.IMAP4.error):
        source.fetch_new(lambda message_id, sender: True)
    fake.header_status = "OK"
    mails = source.fetch_new(lambda message_id, sender: True)
    assert [mail.message_id for mail in mails] == ["<1@kund.se>", "<2@kund.se>"]


def test_the_position_never_passes_a_mail_the_server_left_out(tmp_path: Path) -> None:
    fake = FakeImap({"1": mail_with_id(1), "2": mail_with_id(2), "3": mail_with_id(3)})
    fake.hidden_from_headers = {"2"}
    source = source_for(fake, tmp_path)
    source.fetch_new(lambda message_id, sender: False)
    fake.hidden_from_headers = set()
    mails = source.fetch_new(lambda message_id, sender: message_id == "<2@kund.se>")
    assert [mail.message_id for mail in mails] == ["<2@kund.se>"]
