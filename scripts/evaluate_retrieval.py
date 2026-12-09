"""Measure how often the contract search puts the clause that answers a question near the top.

For every question in rag-eval/questions.json and every search mode (keyword, semantic, hybrid) it records the rank
of the first relevant chunk: one from the right contract that contains the answering passage. No model call is made.

    .venv/bin/python scripts/evaluate_retrieval.py                 # builds a fresh index in a temporary folder
    .venv/bin/python scripts/evaluate_retrieval.py --index rag-eval.sqlite3
"""

import argparse
import json
import sys
import tempfile
from pathlib import Path

from contract_tracker.rag.answer import comparable
from contract_tracker.rag.embeddings import DEFAULT_MODEL, DEFAULT_RERANKER, FastEmbedEmbedder, FastEmbedReranker, Reranker
from contract_tracker.rag.index import build_index
from contract_tracker.rag.retrieval import Hit, Mode, search

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "rag-eval" / "questions.json"
RESULTS = ROOT / "results" / "rag-retrieval.json"
DEPTH = 10
# (label, search mode, rerank)
CONFIGURATIONS: tuple[tuple[str, Mode, bool], ...] = (
    ("keyword", "lexical", False),
    ("semantic", "dense", False),
    ("hybrid", "hybrid", False),
    ("hybrid+rerank", "hybrid", True),
)


def relevant(hit: Hit, document: str, passage: str) -> bool:
    return hit.document_id == document and comparable(passage) in comparable(hit.text)


def first_relevant_rank(hits: list[Hit], document: str, passage: str) -> int | None:
    for rank, hit in enumerate(hits, start=1):
        if relevant(hit, document, passage):
            return rank
    return None


def check_passages(questions: list[dict[str, str]]) -> None:
    # A typo in the question file would silently count as a retrieval miss, so every passage must exist verbatim.
    missing = [
        question["id"] for question in questions
        if comparable(question["passage"]) not in comparable((ROOT / question["document"]).read_text(encoding="utf-8"))
    ]
    if missing:
        sys.exit(f"passage not found in its contract for: {', '.join(missing)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, help="Reuse or build the index here instead of a temporary file")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--reranker", default=DEFAULT_RERANKER)
    arguments = parser.parse_args()
    spec = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    questions: list[dict[str, str]] = spec["questions"]
    check_passages(questions)

    embedder = FastEmbedEmbedder(arguments.model)
    reranker: Reranker = FastEmbedReranker(arguments.reranker)
    with tempfile.TemporaryDirectory() as scratch:
        index_path: Path = arguments.index or Path(scratch) / "rag-eval.sqlite3"
        build_index(index_path, [ROOT / corpus for corpus in spec["corpora"]], embedder)
        ranks: dict[str, dict[str, int | None]] = {label: {} for label, _, _ in CONFIGURATIONS}
        for question in questions:
            for label, mode, rerank in CONFIGURATIONS:
                hits = search(index_path, question["question"], DEPTH, mode, embedder, reranker if rerank else None).hits
                ranks[label][question["id"]] = first_relevant_rank(hits, question["document"], question["passage"])

    summary: dict[str, dict[str, float]] = {}
    print(f"{len(questions)} questions, ranks 1-{DEPTH}; embeddings {arguments.model}, reranker {arguments.reranker}\n")
    print(f"{'search':<15}{'hit@1':>8}{'hit@3':>8}{'hit@5':>8}{'MRR@10':>9}")
    for label, _, _ in CONFIGURATIONS:
        found = list(ranks[label].values())
        metrics = {
            "hit@1": sum(1 for rank in found if rank is not None and rank <= 1) / len(found),
            "hit@3": sum(1 for rank in found if rank is not None and rank <= 3) / len(found),
            "hit@5": sum(1 for rank in found if rank is not None and rank <= 5) / len(found),
            "mrr@10": sum(1 / rank for rank in found if rank is not None) / len(found),
        }
        summary[label] = {name: round(value, 3) for name, value in metrics.items()}
        print(f"{label:<15}{metrics['hit@1']:>8.0%}{metrics['hit@3']:>8.0%}{metrics['hit@5']:>8.0%}{metrics['mrr@10']:>9.2f}")

    misses = {question_id: rank for question_id, rank in ranks["hybrid+rerank"].items() if rank is None or rank > 5}
    if misses:
        print("\nhybrid+rerank misses (not in top 5): " + ", ".join(f"{q} ({r or '>10'})" for q, r in misses.items()))
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(json.dumps({"embedding_model": arguments.model, "reranker": arguments.reranker, "summary": summary, "ranks": ranks}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWrote {RESULTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
