"""The search index: contracts split into chunks, stored in one SQLite file.

The index mirrors the folders it is built from. A file whose content is unchanged is skipped, a changed file is
re-chunked, and a file that is gone is removed, so the index never answers from a contract the operator deleted.
Contract text stays on this machine: the file is covered by the *.sqlite3 rule in .gitignore.
"""

import hashlib
import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pypdf import PdfReader

from contract_tracker.rag.chunking import CHUNKER_VERSION, Chunk, chunk_text, document_title
from contract_tracker.rag.embeddings import Embedder, to_blob

DEFAULT_INDEX = Path("rag.sqlite3")
SUPPORTED_SUFFIXES = (".txt", ".pdf")
EMBED_BATCH = 64

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    path TEXT NOT NULL,
    title TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    characters INTEGER NOT NULL,
    indexed_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    ordinal INTEGER NOT NULL,
    heading TEXT NOT NULL,
    page INTEGER,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding BLOB
);
CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document_id);
-- Diacritics are kept: in Swedish å, ä and ö are letters of their own, not accented a and o.
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    chunk_id UNINDEXED, title, heading, text, tokenize = 'unicode61 remove_diacritics 0'
);
"""


@dataclass(frozen=True)
class SourceDocument:
    id: str
    path: Path
    text: str
    page_starts: list[int] | None


@dataclass(frozen=True)
class IndexReport:
    added: list[str]
    updated: list[str]
    unchanged: int
    removed: list[str]
    chunks: int
    embedding_model: str | None


class EmbeddingModelMismatch(Exception):
    pass


def read_document(path: Path, root: Path) -> SourceDocument:
    # "corpus-blind/blind_02_hiss_service.txt": the folder name keeps two contracts with the same file name apart.
    document_id = path.resolve().relative_to(root.resolve().parent).as_posix() if root.is_dir() else path.name
    if path.suffix.lower() == ".pdf":
        page_starts: list[int] = []
        parts: list[str] = []
        offset = 0
        for page in PdfReader(path).pages:
            page_starts.append(offset)
            page_text = (page.extract_text() or "") + "\n"
            parts.append(page_text)
            offset += len(page_text)
        return SourceDocument(document_id, path, "".join(parts), page_starts)
    return SourceDocument(document_id, path, path.read_text(encoding="utf-8"), None)


def find_documents(roots: Iterable[Path]) -> list[SourceDocument]:
    documents: list[SourceDocument] = []
    for root in roots:
        files = [root] if root.is_file() else sorted(p for p in root.rglob("*") if p.is_file())
        for path in files:
            if path.suffix.lower() in SUPPORTED_SUFFIXES and path.name.lower() != "readme.md":
                documents.append(read_document(path, root))
    return documents


def connect(index_path: Path, read_only: bool = False) -> sqlite3.Connection:
    if read_only:
        if not index_path.exists():
            raise FileNotFoundError(f"no search index at {index_path}; build it with: python -m contract_tracker.rag index <folders>")
        connection = sqlite3.connect(f"{index_path.resolve().as_uri()}?mode=ro", uri=True)
    else:
        connection = sqlite3.connect(index_path)
        connection.executescript(SCHEMA)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def embedding_model(connection: sqlite3.Connection) -> str | None:
    row = connection.execute("SELECT value FROM meta WHERE key = 'embedding_model'").fetchone()
    return str(row[0]) if row else None


def build_index(index_path: Path, roots: Sequence[Path], embedder: Embedder | None) -> IndexReport:
    documents = find_documents(roots)
    with connect(index_path) as connection:
        stored_model = embedding_model(connection)
        has_chunks = connection.execute("SELECT 1 FROM chunks LIMIT 1").fetchone() is not None
        wanted_model = embedder.name if embedder else None
        if has_chunks and stored_model != wanted_model:
            # Mixing vectors from two models, or vectors with none, would rank nonsense without any error.
            raise EmbeddingModelMismatch(
                f"the index was built with embedding model {stored_model!r}, not {wanted_model!r}; "
                f"delete {index_path} and build it again"
            )
        if wanted_model:
            connection.execute(
                "INSERT INTO meta(key, value) VALUES ('embedding_model', ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (wanted_model,),
            )
        else:
            connection.execute("DELETE FROM meta WHERE key = 'embedding_model'")

        known = dict(connection.execute("SELECT id, sha256 FROM documents").fetchall())
        chunker = connection.execute("SELECT value FROM meta WHERE key = 'chunker'").fetchone()
        if chunker is None or chunker[0] != CHUNKER_VERSION:
            # Chunks cut by older rules would stay in the index forever, because the files themselves are unchanged.
            known = {document_id: "" for document_id in known}
            connection.execute(
                "INSERT INTO meta(key, value) VALUES ('chunker', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (CHUNKER_VERSION,),
            )
        added: list[str] = []
        updated: list[str] = []
        unchanged = 0
        for document in documents:
            digest = hashlib.sha256(document.text.encode("utf-8")).hexdigest()
            if known.get(document.id) == digest:
                unchanged += 1
                continue
            (updated if document.id in known else added).append(document.id)
            _remove(connection, document.id)
            _store(connection, document, digest, embedder)

        seen = {document.id for document in documents}
        removed = sorted(set(known) - seen)
        for document_id in removed:
            _remove(connection, document_id)
        chunks = connection.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    connection.close()
    return IndexReport(added, updated, unchanged, removed, int(chunks), wanted_model)


def search_text(title: str, chunk: Chunk) -> str:
    # The contract's title and the section heading go in front of the clause, so "uppsägning i hissavtalet" can
    # match a clause whose own words never name the contract.
    return f"{title}\n{chunk.heading}\n{chunk.text}"


def _store(connection: sqlite3.Connection, document: SourceDocument, digest: str, embedder: Embedder | None) -> None:
    title = document_title(document.text)
    connection.execute(
        "INSERT INTO documents(id, path, title, sha256, characters, indexed_at) VALUES (?, ?, ?, ?, ?, ?)",
        (document.id, str(document.path), title, digest, len(document.text), datetime.now(UTC).isoformat(timespec="seconds")),
    )
    chunks = chunk_text(document.text, document.page_starts)
    vectors: list[bytes | None] = [None] * len(chunks)
    if embedder is not None:
        texts = [search_text(title, chunk) for chunk in chunks]
        for batch_start in range(0, len(texts), EMBED_BATCH):
            batch = embedder.embed_documents(texts[batch_start:batch_start + EMBED_BATCH])
            for offset, embedding in enumerate(batch):
                vectors[batch_start + offset] = to_blob(embedding)
    for chunk, vector in zip(chunks, vectors, strict=True):
        chunk_id = f"{document.id}#{chunk.ordinal}"
        connection.execute(
            "INSERT INTO chunks(id, document_id, ordinal, heading, page, start_offset, end_offset, text, embedding)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (chunk_id, document.id, chunk.ordinal, chunk.heading, chunk.page, chunk.start, chunk.end, chunk.text, vector),
        )
        connection.execute(
            "INSERT INTO chunks_fts(chunk_id, title, heading, text) VALUES (?, ?, ?, ?)",
            (chunk_id, title, chunk.heading, chunk.text),
        )


def _remove(connection: sqlite3.Connection, document_id: str) -> None:
    connection.execute(
        "DELETE FROM chunks_fts WHERE chunk_id IN (SELECT id FROM chunks WHERE document_id = ?)", (document_id,)
    )
    connection.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
    connection.execute("DELETE FROM documents WHERE id = ?", (document_id,))
