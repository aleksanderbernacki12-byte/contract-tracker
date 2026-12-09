"""Find the chunks that answer a question, by keyword and by meaning, and merge the two rankings.

Keyword search (SQLite FTS5, BM25) is exact about names, amounts and clause numbers. Semantic search finds a clause
that says "sägas upp med tre månaders varsel" for the question "notice period?". Each misses what the other finds,
so both run and reciprocal rank fusion merges them: a chunk ranked well by either rises, one ranked well by both
rises most. Fusion uses ranks only, so the two incomparable score scales never need calibrating.
"""

import re
import sqlite3
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

from contract_tracker.rag.embeddings import Embedder, Reranker, dot, from_blob, normalized
from contract_tracker.rag.index import connect, embedding_model

Mode = Literal["hybrid", "lexical", "dense"]
RRF_K = 60
CANDIDATES = 30
# The reranker reads the best RERANK_PER_LIST from each ranking. Taking the fused top N instead lets one noisy list
# crowd out a clause the other ranked well: in the evaluation, keyword noise pushed semantic hits from rank 7-9 to 21+.
RERANK_PER_LIST = 15

STOPWORDS = frozenset(
    """
    och att det som en ett är av för på med till den har de inte om vi så men var vad hur när vilken vilket vilka
    eller kan ska skall får från vid under efter enligt denna detta dessa sig sin sitt sina mitt min mina vår vårt
    the a an and or of to in on for is are be by with what which who when how does do did this that these those it its
    from at as under per any each our we us there their than
    """.split()
)
# Rough Swedish and English stemming for keyword search: "uppsägningstiden" and "uppsägningstid" should meet.
SUFFIXES = ("arnas", "ernas", "ornas", "arna", "erna", "orna", "ande", "ende", "heten", "ingen", "ens", "ets",
            "ing", "ies", "en", "et", "na", "er", "ar", "or", "es", "ed", "s")
TOKEN = re.compile(r"[\wåäöÅÄÖ]+", re.UNICODE)


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    document_id: str
    title: str
    heading: str
    page: int | None
    text: str
    score: float
    lexical_rank: int | None
    dense_rank: int | None


@dataclass(frozen=True)
class SearchResult:
    mode: Mode
    hits: list[Hit]
    note: str | None = None
    reranked: bool = False


def stem(token: str) -> str:
    for suffix in SUFFIXES:
        if token.endswith(suffix) and len(token) - len(suffix) >= 4:
            return token[: -len(suffix)]
    return token


def fts_query(question: str) -> str | None:
    """An FTS5 query that ORs the question's stemmed words as prefixes. Every term is quoted, so a question can
    never inject FTS syntax (NEAR, column filters, a stray quote)."""
    terms: list[str] = []
    for token in TOKEN.findall(question.lower()):
        if token in STOPWORDS or (len(token) < 3 and not token.isdigit()):
            continue
        term = stem(token)
        quoted = '"' + term.replace('"', '""') + '"'
        entry = quoted + "*" if len(term) >= 4 and not term.isdigit() else quoted
        if entry not in terms:
            terms.append(entry)
    return " OR ".join(terms) if terms else None


def lexical_ranking(connection: sqlite3.Connection, question: str, limit: int) -> list[str]:
    query = fts_query(question)
    if query is None:
        return []
    # Column weights: a hit in the clause text counts most, the heading a little, the contract title least.
    rows = connection.execute(
        "SELECT chunk_id FROM chunks_fts WHERE chunks_fts MATCH ? ORDER BY bm25(chunks_fts, 0, 0.3, 0.6, 1.0) LIMIT ?",
        (query, limit),
    ).fetchall()
    return [str(row[0]) for row in rows]


def dense_ranking(connection: sqlite3.Connection, question: str, embedder: Embedder, limit: int) -> list[str]:
    query = normalized(embedder.embed_query(question))
    scored = [
        (dot(query, from_blob(blob)), str(chunk_id))
        for chunk_id, blob in connection.execute("SELECT id, embedding FROM chunks WHERE embedding IS NOT NULL")
    ]
    scored.sort(reverse=True)
    return [chunk_id for _, chunk_id in scored[:limit]]


def fuse(rankings: list[list[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def search(
    index_path: Path,
    question: str,
    k: int = 5,
    mode: Mode = "hybrid",
    embedder: Embedder | None = None,
    reranker: Reranker | None = None,
) -> SearchResult:
    """With a reranker, the best candidates of each ranking are rescored by a cross-encoder that reads question and clause
    together, which judges relevance far better than comparing two separately made vectors."""
    with connect(index_path, read_only=True) as connection:
        stored_model = embedding_model(connection)
        note: str | None = None
        if mode != "lexical" and stored_model is None:
            if mode == "dense":
                raise ValueError("the index has no embeddings; build it with fastembed installed")
            mode, note = "lexical", "the index has no embeddings, so this was a keyword search only"
        elif mode != "lexical" and embedder is None:
            if mode == "dense":
                raise ValueError("semantic search needs the embedding model the index was built with")
            mode, note = "lexical", "the embedding model is not available here, so this was a keyword search only"
        elif mode != "lexical" and embedder is not None and embedder.name != stored_model:
            raise ValueError(f"the index was built with {stored_model}, not {embedder.name}")

        lexical = lexical_ranking(connection, question, CANDIDATES) if mode in ("hybrid", "lexical") else []
        dense = dense_ranking(connection, question, embedder, CANDIDATES) if mode in ("hybrid", "dense") and embedder else []
        fused = fuse([ranking for ranking in (lexical, dense) if ranking])
        if reranker is None:
            hits = [_hit(connection, chunk_id, score, lexical, dense) for chunk_id, score in fused[:k]]
        else:
            shortlist = set(lexical[:RERANK_PER_LIST]) | set(dense[:RERANK_PER_LIST])
            pool = [_hit(connection, chunk_id, score, lexical, dense) for chunk_id, score in fused if chunk_id in shortlist]
            scores = reranker.score(question, [f"{hit.title}\n{hit.heading}\n{hit.text}" for hit in pool]) if pool else []
            ranked = sorted(zip(scores, range(len(pool)), pool, strict=True), key=lambda item: (-item[0], item[1]))
            hits = [replace(hit, score=round(score, 5)) for score, _, hit in ranked[:k]]
    connection.close()
    return SearchResult(mode, hits, note, reranked=reranker is not None)


def _hit(connection: sqlite3.Connection, chunk_id: str, score: float, lexical: list[str], dense: list[str]) -> Hit:
    row = connection.execute(
        "SELECT c.id, c.document_id, d.title, c.heading, c.page, c.text FROM chunks c"
        " JOIN documents d ON d.id = c.document_id WHERE c.id = ?",
        (chunk_id,),
    ).fetchone()
    return Hit(
        chunk_id=row[0], document_id=row[1], title=row[2], heading=row[3], page=row[4], text=row[5],
        score=round(score, 5),
        lexical_rank=lexical.index(chunk_id) + 1 if chunk_id in lexical else None,
        dense_rank=dense.index(chunk_id) + 1 if chunk_id in dense else None,
    )
