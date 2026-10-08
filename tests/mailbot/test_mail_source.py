import imaplib
from email.message import EmailMessage
from typing import Any, cast

from contract_tracker.mailbot.mail_source import ImapMailSource, Thread, parse_incoming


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
    mail = parse_incoming(raw_mail())
    assert mail.message_id == "<abc@kund.se>"
    assert mail.sender_address == "anna@kund.se"
    assert mail.sender_name == "Anna Svensson"
    assert "Mvh Anna" in mail.body_text
    [attachment] = mail.attachments
    assert attachment.filename == "avtal.txt"
    assert attachment.content.decode() == "Avtalstid 36 månader"


def test_parse_keeps_loop_relevant_headers_lowercased() -> None:
    mail = parse_incoming(raw_mail(Auto_Submitted="auto-replied"))
    assert mail.headers["auto-submitted"] == "auto-replied"


def test_thread_points_back_to_original_mail() -> None:
    assert parse_incoming(raw_mail()).thread() == Thread("<abc@kund.se>", "anna@kund.se", "Fwd: Avtal städ")


class FakeImap:
    def __init__(self, messages: dict[str, bytes]) -> None:
        self.messages = messages
        self.fetches: list[tuple[str, str]] = []

    def __enter__(self) -> "FakeImap":
        return self

    def __exit__(self, *exception: object) -> None:
        return None

    def login(self, user: str, password: str) -> tuple[str, list[bytes]]:
        return "OK", [b""]

    def select(self, mailbox: str, readonly: bool = False) -> tuple[str, list[bytes]]:
        return "OK", [b"1"]

    def uid(self, command: str, *arguments: str) -> tuple[str, list[Any]]:
        if command == "SEARCH":
            return "OK", [" ".join(self.messages).encode()]
        uids, spec = arguments
        self.fetches.append((uids, spec))
        fetched: list[Any] = []
        for uid in uids.split(","):
            fetched += [(f"{uid} (UID {uid} BODY[] {{1}}".encode(), self.messages[uid]), b")"]
        return "OK", fetched


def test_only_new_mail_from_wanted_senders_is_downloaded() -> None:
    answered = raw_mail()
    new = raw_mail().replace(b"<abc@kund.se>", b"<new@kund.se>")
    stranger = raw_mail().replace(b"<abc@kund.se>", b"<spam@x.se>").replace(b"anna@kund.se", b"spam@x.se")
    fake = FakeImap({"1": answered, "2": new, "3": stranger})
    source = ImapMailSource("bot@example.com", "secret", "Avtal", connect=lambda: cast(imaplib.IMAP4, fake))

    mails = source.fetch_new(lambda message_id, sender: message_id != "<abc@kund.se>" and sender == "anna@kund.se")

    assert [mail.message_id for mail in mails] == ["<new@kund.se>"]
    full_downloads = [uids for uids, spec in fake.fetches if "HEADER.FIELDS" not in spec]
    assert full_downloads == ["2"]


def test_parse_keeps_only_the_topmost_authentication_results() -> None:
    raw = b"Authentication-Results: mx.google.com; dmarc=pass header.from=kund.se\r\n" + raw_mail(
        Authentication_Results="evil.example; dmarc=pass header.from=kund.se"
    )
    assert parse_incoming(raw).headers["authentication-results"].startswith("mx.google.com")


def test_gmail_connections_give_up_instead_of_hanging(monkeypatch: Any) -> None:
    opened: dict[str, Any] = {}
    monkeypatch.setattr(imaplib, "IMAP4_SSL", lambda host, **options: opened.update(options))
    from contract_tracker.mailbot.mail_source import connect_to_gmail

    connect_to_gmail()
    assert opened["timeout"] > 0
