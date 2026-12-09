"""Split a contract into chunks that follow its clauses.

A notice period answered from half a clause is worse than no answer, so chunks break at clause boundaries rather
than at a fixed character count, and every chunk carries the heading of the section it belongs to. A clause longer
than the limit is split at sentence ends.
"""

import re
from bisect import bisect_right
from dataclasses import dataclass

# Bump when the rules below change: the index re-chunks every contract built with another version.
CHUNKER_VERSION = "2"
MAX_CHUNK_CHARACTERS = 1200
# Only a fragment this short (a title line, a bare heading) is joined to the next section. A short clause keeps its
# own chunk: "§ 4 Garanti" in two sentences is exactly what a question about the warranty should land on.
MIN_CHUNK_CHARACTERS = 80

# A line that opens a new section: "§ 5 Avtalstid", "5. AVTALSTID", "9 Term and Termination", "BILAGA 2 – ...",
# "Schedule 1", "ARTICLE 4". Sub-clauses such as "9.2 ..." are not headings; they only end a paragraph.
SECTION_HEADING = re.compile(
    r"""^\s*(
        §\s*\d+[a-z]?\b.{0,80}
      | \d{1,2}\.?\s+[A-ZÅÄÖ][^\n.]{1,80}
      | (BILAGA|Bilaga|APPENDIX|Appendix|SCHEDULE|Schedule|ANNEX|Annex|ARTICLE|Article|Artikel|SECTION|Section)\s+[\dA-Z]+.{0,80}
    )\s*$""",
    re.VERBOSE,
)
SUB_CLAUSE = re.compile(r"^\s*(\d{1,2}\.\d{1,2}(\.\d{1,2})?|\([a-z0-9]{1,3}\)|[a-z]\))\s")
SENTENCE_END = re.compile(r"(?<=[.;:])\s+(?=[A-ZÅÄÖ0-9(])")


@dataclass(frozen=True)
class Chunk:
    ordinal: int
    heading: str
    text: str
    start: int
    end: int
    page: int | None


@dataclass(frozen=True)
class _Block:
    heading: str
    start: int
    end: int


def is_heading(line: str) -> bool:
    stripped = line.strip()
    if not stripped or len(stripped) > 90 or SUB_CLAUSE.match(stripped):
        return False
    if SECTION_HEADING.match(stripped):
        return True
    # A short line in capitals, such as "AVTALSTID OCH UPPSÄGNING".
    letters = [character for character in stripped if character.isalpha()]
    return len(letters) >= 6 and all(character.isupper() for character in letters)


def document_title(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:120]
    return ""


def chunk_text(text: str, page_starts: list[int] | None = None) -> list[Chunk]:
    """page_starts holds the offset where each PDF page begins; None for plain text."""
    blocks = _blocks(text)
    chunks: list[Chunk] = []
    current: list[_Block] = []

    def flush() -> None:
        if not current:
            return
        start, end = current[0].start, current[-1].end
        for piece_start, piece_end in _split_long(text, start, end):
            body = text[piece_start:piece_end].strip()
            if body:
                page = bisect_right(page_starts, piece_start) if page_starts else None
                chunks.append(Chunk(len(chunks), current[0].heading, body, piece_start, piece_end, page))
        current.clear()

    for block in blocks:
        size = (block.end - current[0].start) if current else 0
        new_section = bool(current) and block.heading != current[0].heading
        # A fragment that is still tiny joins the next section, so a bare heading never becomes its own chunk.
        if current and (size > MAX_CHUNK_CHARACTERS or (new_section and current[-1].end - current[0].start >= MIN_CHUNK_CHARACTERS)):
            flush()
        current.append(block)
    flush()
    return chunks


def _blocks(text: str) -> list[_Block]:
    """Paragraphs and sub-clauses, each tagged with the heading of the section it sits in."""
    blocks: list[_Block] = []
    heading = ""
    start: int | None = None
    offset = 0
    for line in text.splitlines(keepends=True):
        line_start, offset = offset, offset + len(line)
        stripped = line.strip()
        opens_block = not stripped or is_heading(line) or bool(SUB_CLAUSE.match(line))
        if opens_block and start is not None:
            blocks.append(_Block(heading, start, line_start))
            start = None
        if not stripped:
            continue
        if is_heading(line):
            heading = stripped[:120]
        if start is None:
            start = line_start
    if start is not None:
        blocks.append(_Block(heading, start, len(text)))
    return blocks


def _split_long(text: str, start: int, end: int) -> list[tuple[int, int]]:
    if end - start <= MAX_CHUNK_CHARACTERS:
        return [(start, end)]
    pieces: list[tuple[int, int]] = []
    piece_start = start
    last_break = start
    for match in SENTENCE_END.finditer(text, start, end):
        if match.start() - piece_start > MAX_CHUNK_CHARACTERS and last_break > piece_start:
            pieces.append((piece_start, last_break))
            piece_start = last_break
        last_break = match.end()
    # One sentence over the limit is cut at the limit; quoting it still works because offsets stay exact.
    while end - piece_start > MAX_CHUNK_CHARACTERS * 2:
        pieces.append((piece_start, piece_start + MAX_CHUNK_CHARACTERS))
        piece_start += MAX_CHUNK_CHARACTERS
    if end - piece_start > MAX_CHUNK_CHARACTERS and piece_start < last_break < end:
        pieces.append((piece_start, last_break))
        piece_start = last_break
    pieces.append((piece_start, end))
    return pieces
