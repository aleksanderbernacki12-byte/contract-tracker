from email.message import EmailMessage

from contract_tracker.mailbot.mail_source import Thread, parse_incoming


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
