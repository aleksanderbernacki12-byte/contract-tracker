from io import BytesIO

from pypdf import PdfWriter

from contract_tracker.mailbot.contract_text import (
    MAX_ATTACHMENT_BYTES,
    MAX_PAGES,
    MAX_TEXT_CHARACTERS,
    Attachment,
    ContractText,
    Unreadable,
    contract_text,
)


def blank_pdf(pages: int = 1) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=595, height=842)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def test_all_attachments_become_one_contract_with_file_headings() -> None:
    text = contract_text([
        Attachment("avtal.txt", "§ 5 Avtalstid 36 månader".encode()),
        Attachment("bilaga2.txt", "Uppsägningstid sex månader".encode()),
    ])
    assert isinstance(text, ContractText)
    assert "=== avtal.txt ===" in text.text and "=== bilaga2.txt ===" in text.text
    assert text.text.index("avtal.txt") < text.text.index("bilaga2.txt")
    assert text.omitted == []


def test_no_attachment_is_unreadable() -> None:
    assert isinstance(contract_text([]), Unreadable)


def test_unsupported_format_is_unreadable() -> None:
    result = contract_text([Attachment("avtal.docx", b"PK\x03\x04")])
    assert isinstance(result, Unreadable)
    assert "PDF" in result.reason


def test_pdf_without_text_layer_is_unreadable() -> None:
    result = contract_text([Attachment("skannat.pdf", blank_pdf())])
    assert isinstance(result, Unreadable)
    assert "inskannad" in result.reason


def test_unsupported_files_next_to_a_contract_are_reported_as_omitted() -> None:
    text = contract_text([Attachment("logo.png", b"\x89PNG"), Attachment("avtal.txt", b"Avtalstid 12 manader")])
    assert isinstance(text, ContractText) and "logo.png" not in text.text
    assert text.omitted == ["logo.png: format not read"]


def test_scanned_appendix_next_to_a_readable_contract_is_reported_as_omitted() -> None:
    text = contract_text([Attachment("avtal.txt", b"Avtalstid 12 manader"), Attachment("tillagg.pdf", blank_pdf())])
    assert isinstance(text, ContractText) and "tillagg.pdf" not in text.text
    assert text.omitted == ["tillagg.pdf: no readable text"]


def test_corrupt_pdf_is_unreadable_instead_of_crashing() -> None:
    result = contract_text([Attachment("avtal.pdf", b"%PDF-1.4 truncated")])
    assert isinstance(result, Unreadable)
    assert "gick inte att öppna" in result.reason


def test_attachments_over_the_size_limit_are_not_read() -> None:
    result = contract_text([Attachment("avtal.txt", b"x" * (MAX_ATTACHMENT_BYTES + 1))])
    assert isinstance(result, Unreadable) and "för stort" in result.reason


def test_pdfs_over_the_page_limit_are_not_read() -> None:
    result = contract_text([Attachment("avtal.pdf", blank_pdf(MAX_PAGES + 1))])
    assert isinstance(result, Unreadable) and "för stort" in result.reason


def test_text_over_the_character_limit_is_not_sent_on() -> None:
    result = contract_text([Attachment("avtal.txt", b"x" * (MAX_TEXT_CHARACTERS + 1))])
    assert isinstance(result, Unreadable) and "för stort" in result.reason
