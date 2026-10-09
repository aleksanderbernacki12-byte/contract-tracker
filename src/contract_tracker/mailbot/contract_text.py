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
        return Unreadable("Bilagan har ett format vi inte läser än. Skicka avtalet som PDF.")
    # Main contract and appendices often arrive as separate files but must be read as one contract.
    try:
        sections = [(item.filename, attachment_text(item)) for item in supported]
    except PyPdfError:
        return Unreadable("PDF:en gick inte att öppna. Exportera den på nytt och skicka igen.")
    readable = [(filename, text) for filename, text in sections if text.strip()]
    if not readable:
        return Unreadable("PDF:en saknar text och verkar vara inskannad. Skicka en PDF med sökbar text.")
    omitted = [f"{item.filename}: format not read" for item in attachments if item not in supported]
    omitted += [f"{filename}: no readable text" for filename, text in sections if not text.strip()]
    return ContractText("\n\n".join(f"=== {filename} ===\n{text}" for filename, text in readable), omitted)


def attachment_text(attachment: Attachment) -> str:
    if attachment.filename.lower().endswith(".pdf"):
        return "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(attachment.content)).pages)
    return attachment.content.decode("utf-8", errors="replace")
