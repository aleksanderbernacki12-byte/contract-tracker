from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath

from pypdf import PdfReader
from pypdf.errors import PyPdfError

SUPPORTED_SUFFIXES = (".pdf", ".txt")
# Far above the largest real contract seen (116 pages, 163,000 characters), low enough to stop a runaway file before
# it costs parsing time and a model call.
MAX_ATTACHMENT_BYTES = 40 * 1024 * 1024
MAX_PAGES = 500
MAX_TEXT_CHARACTERS = 600_000


@dataclass(frozen=True)
class Attachment:
    filename: str
    content: bytes


@dataclass(frozen=True)
class Unreadable:
    reason: str


TOO_LARGE = Unreadable(
    "The agreement is too large to read automatically. Send the main agreement and the appendices that govern"
    " the term, termination and price."
)


@dataclass(frozen=True)
class ContractText:
    text: str
    # A scanned amendment can change the notice period, so a person must judge every file that was left out.
    omitted: list[str]


def contract_text(attachments: list[Attachment]) -> ContractText | Unreadable:
    if not attachments:
        return Unreadable("Mejlet saknade bilaga. Skicka avtalet som PDF-bilaga.")
    supported = [item for item in attachments if PurePath(item.filename).suffix.lower() in SUPPORTED_SUFFIXES]
    if not supported:
        return Unreadable("The attachment is in a format we do not read yet. Send the agreement as a PDF.")
    if sum(len(item.content) for item in supported) > MAX_ATTACHMENT_BYTES:
        return TOO_LARGE
    # Main contract and appendices often arrive as separate files but must be read as one contract.
    try:
        opened = [(item, PdfReader(BytesIO(item.content)) if is_pdf(item) else None) for item in supported]
        if sum(len(reader.pages) for _, reader in opened if reader is not None) > MAX_PAGES:
            return TOO_LARGE
        sections = [(item.filename, attachment_text(item, reader)) for item, reader in opened]
    except PyPdfError:
        return Unreadable("The PDF could not be opened. Export it again and resend it.")
    readable = [(filename, text) for filename, text in sections if text.strip()]
    if not readable:
        return Unreadable("The PDF has no text and seems to be scanned. Send a PDF with searchable text.")
    omitted = [f"{item.filename}: format not read" for item in attachments if item not in supported]
    omitted += [f"{filename}: no readable text" for filename, text in sections if not text.strip()]
    text = "\n\n".join(f"=== {filename} ===\n{text}" for filename, text in readable)
    if len(text) > MAX_TEXT_CHARACTERS:
        return TOO_LARGE
    return ContractText(text, omitted)


def is_pdf(attachment: Attachment) -> bool:
    return attachment.filename.lower().endswith(".pdf")


def attachment_text(attachment: Attachment, reader: PdfReader | None) -> str:
    if reader is not None:
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    return attachment.content.decode("utf-8", errors="replace")
