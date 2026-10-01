import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from contract_tracker.date_engine import calendar_events
from contract_tracker.api_extraction import build_api_extractor
from contract_tracker.extraction import ClaudeCliExtractor, ExtractionError, Extractor, SenderContext, read_contract_text
from contract_tracker.models import ContractTerms, ExtractedTerms
from contract_tracker.review_gate import review

ROOT = Path(__file__).resolve().parent.parent
SYNTHETIC_CORPUS = ROOT / "corpus"
SYNTHETIC_RESULTS = ROOT / "results" / "evaluation.json"
# Defaults for the synthetic corpus; other corpora set their own sender or party in the answer key.
REFERENCE_DATE = date(2026, 10, 1)
DEFAULT_SENDER = SenderContext(
    address="anna.svensson@exempelgarden.se",
    name="Anna Svensson",
    signature="Hej, här kommer ett nytt avtal.\n\nMed vänlig hälsning\nAnna Svensson\nFastighets AB Exempelgården",
)
COMPARED_FIELDS = [
    "counterparty_name",
    "effective_date",
    "initial_term_months",
    "notice_period",
    "auto_renews",
    "renewal_term_months",
    "milestone_keywords",
    "extension_option",
    "open_ended",
]


def sender_for(key: dict[str, Any]) -> SenderContext:
    if "sender" in key:
        return SenderContext(**key["sender"])
    if "our_party" in key:
        return SenderContext(address="avtal@example.se", name="", signature=f"Med vänlig hälsning\n{key['our_party']}")
    return DEFAULT_SENDER


def reference_date(key: dict[str, Any]) -> date:
    return date.fromisoformat(key["reference_date"]) if "reference_date" in key else REFERENCE_DATE


def contract_path(corpus: Path, name: str) -> Path:
    [path] = [path for path in corpus.glob(f"{name}.*") if path.suffix in (".txt", ".pdf")]
    return path


def load_key(corpus: Path, name: str) -> dict[str, Any]:
    key: dict[str, Any] = json.loads((corpus / "expected" / f"{name}.json").read_text(encoding="utf-8"))
    return key


def first_deadline(extracted: ExtractedTerms, today: date) -> date | None:
    try:
        events = calendar_events(ContractTerms.model_validate(extracted.model_dump()), today)
    except (ValidationError, ValueError):
        return None
    return min((event.date for event in events if event.kind != "warning"), default=None)


def evaluate_contract(extractor: Extractor, corpus: Path, name: str, run: int) -> dict[str, Any]:
    source = read_contract_text(contract_path(corpus, name))
    key = load_key(corpus, name)
    try:
        extracted = extractor.extract(source, sender_for(key))
    except ExtractionError as error:
        # A failed extraction never reaches the calendar, so it counts as routed to review.
        return {"name": name, "run": run, "error": str(error), "needs_review": True, "reasons": ["extraction failed"],
                "deadline": None, "field_matches": {}, "key": key}

    return score(name, run, extracted, source, key)


def score(name: str, run: int, extracted: ExtractedTerms, source: str, key: dict[str, Any]) -> dict[str, Any]:
    decision = review(extracted, source, reference_date(key))
    deadline = first_deadline(extracted, reference_date(key))
    return {
        "name": name,
        "run": run,
        "extracted": extracted.model_dump(mode="json"),
        "needs_review": decision.needs_review,
        "reasons": decision.reasons,
        "deadline": deadline.isoformat() if deadline else None,
        "field_matches": field_matches(extracted, key),
        "key": key,
    }


def rescore(corpus: Path, result: dict[str, Any]) -> dict[str, Any]:
    key = load_key(corpus, result["name"])
    if "extracted" not in result:
        return {**result, "key": key}
    source = read_contract_text(contract_path(corpus, result["name"]))
    return score(result["name"], result["run"], ExtractedTerms.model_validate(result["extracted"]), source, key)


def field_matches(extracted: ExtractedTerms, key: dict[str, Any]) -> dict[str, bool]:
    actual = extracted.model_dump(mode="json")
    matches = {
        field: actual[field] == key.get(field)
        for field in COMPARED_FIELDS
        if field not in ("counterparty_name", "milestone_keywords")
    }
    matches["counterparty_name"] = normalize(actual["counterparty_name"]) == normalize(key["counterparty_name"])
    descriptions = " ".join(milestone["description"] for milestone in actual["financial_milestones"]).casefold()
    matches["milestone_keywords"] = all(keyword.casefold() in descriptions for keyword in key["milestone_keywords"])
    return matches


def normalize(text: str | None) -> str | None:
    return " ".join(text.split()).casefold() if text is not None else None


def is_silent_error(result: dict[str, Any]) -> bool:
    if result["needs_review"]:
        return False
    return bool(result["key"]["needs_review"] or result["deadline"] != result["key"]["expected_deadline"])


def report(results: list[dict[str, Any]]) -> None:
    print(f"{'contract':28} run  review  deadline     expected     silent  reasons")
    for result in results:
        print(
            f"{result['name']:28} {result['run']:>3}  {'yes' if result['needs_review'] else 'no':6}  "
            f"{result['deadline'] or '-':11}  {result['key']['expected_deadline'] or '-':11}  "
            f"{'YES' if is_silent_error(result) else '':6}  {'; '.join(result['reasons'])}"
        )

    extracted_results = [result for result in results if result["field_matches"]]
    print("\nField accuracy:")
    for field in COMPARED_FIELDS:
        correct = sum(result["field_matches"][field] for result in extracted_results)
        print(f"  {field:22} {correct}/{len(extracted_results)}")

    with_deadline = [result for result in results if result["key"]["expected_deadline"]]
    exact = sum(result["deadline"] == result["key"]["expected_deadline"] for result in with_deadline)
    print(f"\nExact deadline: {exact}/{len(with_deadline)}")

    true_positive = sum(result["needs_review"] and result["key"]["needs_review"] for result in results)
    flagged = sum(result["needs_review"] for result in results)
    expected_flags = sum(result["key"]["needs_review"] for result in results)
    print(f"Gate precision: {true_positive}/{flagged}   recall: {true_positive}/{expected_flags}")
    print(f"SILENT ERRORS: {sum(is_silent_error(result) for result in results)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=SYNTHETIC_CORPUS)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--extractor", choices=("cli", "api"), default="cli")
    parser.add_argument("--api-account", help="Keychain account holding the API key (the bot's address)")
    parser.add_argument("--only", nargs="*", help="Contract names without extension")
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Re-score saved extractions with the current engine, gate and answer keys without calling Claude",
    )
    arguments = parser.parse_args()
    corpus: Path = arguments.corpus.resolve()
    # Real-contract results stay inside the git-ignored corpus folder.
    results_path = SYNTHETIC_RESULTS if corpus == SYNTHETIC_CORPUS else corpus / "evaluation.json"

    if arguments.report_only:
        report([rescore(corpus, result) for result in json.loads(results_path.read_text(encoding="utf-8"))])
        return

    extractor: Extractor = (
        build_api_extractor(arguments.api_account) if arguments.extractor == "api" else ClaudeCliExtractor()
    )
    names = arguments.only or sorted(path.stem for path in corpus.iterdir() if path.suffix in (".txt", ".pdf"))
    jobs = [(name, run) for run in range(1, arguments.runs + 1) for name in names]
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda job: evaluate_contract(extractor, corpus, *job), jobs))

    results_path.parent.mkdir(exist_ok=True)
    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report(results)


if __name__ == "__main__":
    main()
