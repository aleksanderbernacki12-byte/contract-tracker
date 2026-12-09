"""Command line for the contract search.

    python -m contract_tracker.rag index corpus corpus-blind      # build or refresh the index from folders
    python -m contract_tracker.rag search "uppsägningstid hissavtalet"
    python -m contract_tracker.rag ask "Hur lång är uppsägningstiden i hissavtalet?"
"""

import argparse
import sys
from pathlib import Path

from contract_tracker.extraction import ExtractionError
from contract_tracker.rag.answer import answer_question
from contract_tracker.rag.embeddings import (
    DEFAULT_MODEL,
    Embedder,
    EmbeddingsUnavailable,
    FastEmbedEmbedder,
    FastEmbedReranker,
    Reranker,
)
from contract_tracker.rag.index import DEFAULT_INDEX, EmbeddingModelMismatch, build_index, connect, embedding_model
from contract_tracker.rag.retrieval import Hit, search


def query_embedder(index_path: Path) -> Embedder | None:
    """The embedder the index was built with, or None when the index has none or fastembed is missing."""
    with connect(index_path, read_only=True) as connection:
        model = embedding_model(connection)
    connection.close()
    if model is None:
        return None
    try:
        return FastEmbedEmbedder(model)
    except EmbeddingsUnavailable:
        return None


def query_reranker() -> Reranker | None:
    try:
        return FastEmbedReranker()
    except EmbeddingsUnavailable:
        return None


def location(hit: Hit) -> str:
    parts = [hit.title, hit.heading] + ([f"s. {hit.page}"] if hit.page else [])
    return " › ".join(part for part in parts if part)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m contract_tracker.rag")
    parser.add_argument("--index", type=Path, default=DEFAULT_INDEX)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("index", help="Build or refresh the index from folders or files")
    build.add_argument("paths", type=Path, nargs="+")
    build.add_argument("--no-embeddings", action="store_true", help="Keyword search only")
    build.add_argument("--model", default=DEFAULT_MODEL)
    find = commands.add_parser("search", help="Show the best matching clauses; no model call")
    find.add_argument("question")
    find.add_argument("-k", type=int, default=5)
    find.add_argument("--mode", choices=["hybrid", "lexical", "dense"], default="hybrid")
    find.add_argument("--no-rerank", action="store_true")
    ask = commands.add_parser("ask", help="Answer from the best matching clauses, with checked quotes")
    ask.add_argument("question")
    ask.add_argument("-k", type=int, default=6)
    ask.add_argument("--no-rerank", action="store_true")
    arguments = parser.parse_args(argv)
    index_path: Path = arguments.index

    if arguments.command == "index":
        embedder: Embedder | None = None
        if not arguments.no_embeddings:
            try:
                embedder = FastEmbedEmbedder(arguments.model)
            except EmbeddingsUnavailable as error:
                sys.exit(f"{error}\nOr build a keyword-only index with --no-embeddings.")
        try:
            report = build_index(index_path, arguments.paths, embedder)
        except EmbeddingModelMismatch as error:
            sys.exit(str(error))
        print(f"{len(report.added)} added, {len(report.updated)} updated, {report.unchanged} unchanged, "
              f"{len(report.removed)} removed; {report.chunks} chunks; "
              f"embeddings: {report.embedding_model or 'none (keyword search only)'}")
        return

    try:
        embedder = query_embedder(index_path)
        reranker = None if arguments.no_rerank or embedder is None else query_reranker()
        result = search(index_path, arguments.question, arguments.k,
                        arguments.mode if arguments.command == "search" else "hybrid", embedder, reranker)
    except (FileNotFoundError, ValueError) as error:
        sys.exit(str(error))
    if result.note:
        print(f"Note: {result.note}\n")

    if arguments.command == "search":
        for number, hit in enumerate(result.hits, start=1):
            ranks = f"keyword #{hit.lexical_rank or '-'}, semantic #{hit.dense_rank or '-'}" + (", reranked" if result.reranked else "")
            print(f"{number}. {location(hit)}  [{hit.chunk_id}; {ranks}]")
            print("   " + hit.text[:300].replace("\n", "\n   ") + ("…" if len(hit.text) > 300 else "") + "\n")
        return

    try:
        answer = answer_question(arguments.question, result.hits)
    except ExtractionError as error:
        sys.exit(f"The model could not be reached: {error}")
    if answer.status == "withheld":
        print("Answer withheld: its quotes could not be found in the contracts.")
        for problem in answer.problems:
            print(f"  - {problem}")
        sys.exit(2)
    print(answer.answer)
    if answer.status == "insufficient_evidence":
        sys.exit(3)
    print()
    by_id = {hit.chunk_id: hit for hit in result.hits}
    for citation in answer.citations:
        print(f'  "{citation.quote}"\n    — {location(by_id[citation.excerpt_id])}')


if __name__ == "__main__":
    main()
