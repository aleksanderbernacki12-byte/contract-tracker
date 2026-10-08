from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath

from pypdf import PdfReader
from pypdf.errors import PyPdfError

SUPPORTED_SUFFIXES = (".pdf", ".txt")


@dataclass(frozen=True)
class Attachment:
    filename: str
    content: bytes


@dataclass(frozen=True)
class Unreadable:
    reason: str


def contract_text(attachments: list[Attachment]) -> str | Unreadable:
    if not attachments:
        return Unreadable("Mejlet saknade bilaga. Skicka avtalet som PDF-bilaga.")
    supported = [item for item in attachments if PurePath(item.filename).suffix.lower() in SUPPORTED_SUFFIXES]
    if not supported:
        return Unreadable("Bilagan har ett format vi inte läser än. Skicka avtalet som PDF.")
    # Main contract and appendices often arrive as separate files but must be read as one contract.
    try:
        sections = [(item.filename, attachment_text(item)) for item in supported]
    except PyPdfError:
        return Unreadable("PDF:en gick inte att öppna. Exportera den på nytt och skicka igen.")
    if not any(text.strip() for _, text in sections):
        return Unreadable("PDF:en saknar text och verkar vara inskannad. Skicka en PDF med sökbar text.")
    return "\n\n".join(f"=== {filename} ===\n{text}" for filename, text in sections)


def attachment_text(attachment: Attachment) -> str:
    if attachment.filename.lower().endswith(".pdf"):
        return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(attachment.content)).pages)
    return attachment.content.decode("utf-8", errors="replace")
