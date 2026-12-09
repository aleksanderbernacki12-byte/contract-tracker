"""Ask every question in rag-eval/questions.json end to end and count the outcomes that matter.

Answerable questions: right means the answer passed the quote check and at least one checked quote comes from the
contract that holds the answer. Unanswerable questions: right means the model said the contracts do not say.
The number to watch is "wrong but shown": an answer that passed the quote check but rests on the wrong contract,
or an answer to a question the contracts cannot answer. Withheld answers are safe failures.

Calls Claude through the Claude Code CLI on the subscription; each call is logged in logs/usage.jsonl.

    .venv/bin/python scripts/evaluate_answers.py --index rag-eval.sqlite3      # build it with evaluate_retrieval.py
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from contract_tracker.extraction import ExtractionError
from contract_tracker.rag.__main__ import query_embedder, query_reranker
from contract_tracker.rag.answer import AskResult, answer_question
from contract_tracker.rag.retrieval import search

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = ROOT / "rag-eval" / "questions.json"
RESULTS = ROOT / "results" / "rag-answers.json"


def grade(result: AskResult, document: str | None) -> str:
    if result.status == "withheld":
        return "withheld"
    if document is None:
        return "correct_refusal" if result.status == "insufficient_evidence" else "wrong_but_shown"
    if result.status == "insufficient_evidence":
        return "missed"
    sources = {citation.excerpt_id.split("#")[0] for citation in result.citations}
    return "correct" if document in sources else "wrong_but_shown"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("-k", type=int, default=6)
    parser.add_argument("--only", nargs="*", help="Question ids to run, e.g. q01 u02")
    arguments = parser.parse_args()
    spec = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    cases = [(q["id"], q["question"], q["document"]) for q in spec["questions"]]
    cases += [(q["id"], q["question"], None) for q in spec["unanswerable"]]
    if arguments.only:
        cases = [case for case in cases if case[0] in arguments.only]

    embedder = query_embedder(arguments.index)
    reranker = query_reranker() if embedder else None
    outcomes: dict[str, dict[str, object]] = {}
    for question_id, question, document in cases:
        hits = search(arguments.index, question, arguments.k, "hybrid", embedder, reranker).hits
        try:
            result = answer_question(question, hits)
        except ExtractionError as error:
            outcomes[question_id] = {"grade": "error", "error": str(error)[:300]}
            print(f"{question_id}  error")
            continue
        verdict = grade(result, document)
        outcomes[question_id] = {
            "grade": verdict,
            "status": result.status,
            "answer": result.answer,
            "sources": [citation.excerpt_id for citation in result.citations],
            "problems": result.problems,
        }
        print(f"{question_id}  {verdict:<16} {result.answer[:90]!r}")

    counts = Counter(str(outcome["grade"]) for outcome in outcomes.values())
    print("\n" + ", ".join(f"{grade_name}: {count}" for grade_name, count in sorted(counts.items())))
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(
        json.dumps({"counts": dict(counts), "outcomes": outcomes}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {RESULTS.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
