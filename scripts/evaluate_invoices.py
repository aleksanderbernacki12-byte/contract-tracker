"""Run the invoice check on a corpus of contract/invoice pairs and score it against hand-written answer keys."""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from contract_tracker.extraction import ClaudeCliExtractor, ExtractionError, SenderContext, read_contract_text
from contract_tracker.invoices.index_source import LocalIndexTable
from contract_tracker.invoices.invoice_extraction import InvoiceExtractor
from contract_tracker.invoices.invoice_gate import assess
from contract_tracker.invoices.price_extraction import PriceExtractor
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms
from contract_tracker.models import ExtractedTerms

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CORPUS = ROOT / "corpus-invoices"
TOLERANCE = Decimal("1.00")
CHECKED_KINDS = ("price", "period")
SENDER = SenderContext(
    address="anna.svensson@exempelgarden.se",
    name="",
    signature="Med vänlig hälsning\nAnna Svensson\nFastighets AB Exempelgården",
)


def load_key(corpus: Path, name: str) -> dict[str, Any]:
    key: dict[str, Any] = json.loads((corpus / "expected" / f"{name}.json").read_text(encoding="utf-8"))
    return key


def document_path(folder: Path, name: str) -> Path:
    [path] = [path for path in folder.glob(f"{name}.*") if path.suffix in (".txt", ".pdf")]
    return path


def extract_contract(corpus: Path, contract: str) -> dict[str, Any]:
    text = read_contract_text(document_path(corpus / "contracts", contract))
    try:
        return {
            "extracted": ClaudeCliExtractor().extract(text, SENDER).model_dump(mode="json"),
            "price_terms": PriceExtractor().extract(text).model_dump(mode="json"),
        }
    except ExtractionError as error:
        return {"error": str(error)}


def extract_invoice(corpus: Path, name: str, contract_raw: dict[str, Any]) -> dict[str, Any]:
    if "error" in contract_raw:
        return contract_raw
    text = read_contract_text(document_path(corpus / "invoices", name))
    try:
        invoice = InvoiceExtractor().extract(text, PriceTerms.model_validate(contract_raw["price_terms"]))
    except ExtractionError as error:
        return {"error": str(error)}
    return {**contract_raw, "invoice": invoice.model_dump(mode="json")}


def score(corpus: Path, name: str, raw: dict[str, Any]) -> dict[str, Any]:
    key = load_key(corpus, name)
    if "error" in raw:
        # A failed extraction never reaches the customer, so it counts as routed to review.
        return {"name": name, "raw": raw, "outcome": "review", "reasons": ["extraction failed"], "findings": [],
                "key": key}
    contract_text = read_contract_text(document_path(corpus / "contracts", key["contract"]))
    terminated_per = date.fromisoformat(key["terminated_per"]) if key["terminated_per"] else None
    assessment = assess(
        ExtractedTerms.model_validate(raw["extracted"]),
        PriceTerms.model_validate(raw["price_terms"]),
        InvoiceData.model_validate(raw["invoice"]),
        contract_text,
        LocalIndexTable(),
        terminated_per,
    )
    findings = assessment.result.findings if assessment.result is not None else []
    return {
        "name": name,
        "raw": raw,
        "outcome": assessment.outcome,
        "reasons": assessment.reasons,
        "findings": [
            {"kind": finding.kind, "invoice_line": finding.invoice_line,
             "difference": str(finding.difference) if finding.difference is not None else None}
            for finding in findings
        ],
        "key": key,
    }


def checked(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    relevant = [finding for finding in findings if finding["kind"] in CHECKED_KINDS]
    return sorted(relevant, key=lambda finding: (finding["kind"], finding["invoice_line"] if finding["invoice_line"] is not None else -1))


def findings_match(actual: list[dict[str, Any]], expected: list[dict[str, Any]]) -> bool:
    actual_checked, expected_checked = checked(actual), checked(expected)
    if [(f["kind"], f["invoice_line"]) for f in actual_checked] != [(f["kind"], f["invoice_line"]) for f in expected_checked]:
        return False
    return all(
        abs(Decimal(found["difference"]) - Decimal(wanted["difference"])) <= TOLERANCE
        for found, wanted in zip(actual_checked, expected_checked)
    )


def is_silent_error(result: dict[str, Any]) -> bool:
    if result["outcome"] == "review":
        return False
    key = result["key"]
    return bool(key["needs_review"] or result["outcome"] != key["outcome"]
                or not findings_match(result["findings"], key["findings"]))


def extraction_failed(result: dict[str, Any]) -> bool:
    return "error" in result["raw"]


def report(results: list[dict[str, Any]]) -> None:
    print(f"{'pair':34} outcome    expected   silent  reasons / findings")
    for result in results:
        details = "; ".join(result["reasons"]) or "; ".join(
            f"{f['kind']} line {f['invoice_line']} {f['difference']}" for f in checked(result["findings"])
        )
        print(f"{result['name']:34} {result['outcome']:10} {result['key']['outcome']:10} "
              f"{'YES' if is_silent_error(result) else '':6}  {details}")

    decidable = [result for result in results if not result["key"]["needs_review"]]
    exact = sum(result["outcome"] == result["key"]["outcome"] and findings_match(result["findings"], result["key"]["findings"])
                for result in decidable)
    extracted_results = [result for result in results if not extraction_failed(result)]
    flagged = sum(result["outcome"] == "review" for result in extracted_results)
    expected_flags = sum(result["key"]["needs_review"] for result in extracted_results)
    true_positive = sum(result["outcome"] == "review" and result["key"]["needs_review"] for result in extracted_results)
    clean = [result for result in extracted_results if result["key"]["outcome"] == "ok"]
    needless = sum(result["outcome"] == "review" for result in clean)
    print(f"\nExact outcome and amounts: {exact}/{len(decidable)}")
    print(f"Extraction failures: {sum(extraction_failed(result) for result in results)}")
    print(f"Gate precision: {true_positive}/{flagged}   recall: {true_positive}/{expected_flags}")
    print(f"Clean invoices sent to review: {needless}/{len(clean)}")
    print(f"SILENT ERRORS: {sum(is_silent_error(result) for result in results)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--only", nargs="+", help="Invoice names without extension")
    parser.add_argument("--report-only", action="store_true",
                        help="Re-score saved extractions with the current check, gate and keys without calling Claude")
    arguments = parser.parse_args()
    corpus: Path = arguments.corpus.resolve()
    results_path = corpus / "evaluation.json"

    if arguments.report_only:
        saved = json.loads(results_path.read_text(encoding="utf-8"))
        report([score(corpus, result["name"], result["raw"]) for result in saved])
        return

    names = arguments.only or sorted(path.stem for path in (corpus / "invoices").iterdir() if path.suffix in (".txt", ".pdf"))
    contracts = sorted({load_key(corpus, name)["contract"] for name in names})
    with ThreadPoolExecutor(max_workers=4) as executor:
        contract_raws = dict(zip(contracts, executor.map(lambda contract: extract_contract(corpus, contract), contracts)))
        raws = list(executor.map(lambda name: extract_invoice(corpus, name, contract_raws[load_key(corpus, name)["contract"]]), names))

    fresh = [{"name": name, "raw": raw} for name, raw in zip(names, raws)]
    if arguments.only and results_path.exists():
        replaced = set(names)
        fresh = sorted(
            [entry for entry in json.loads(results_path.read_text(encoding="utf-8")) if entry["name"] not in replaced] + fresh,
            key=lambda entry: entry["name"],
        )
    results_path.write_text(json.dumps(fresh, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    results = [score(corpus, entry["name"], entry["raw"]) for entry in fresh]
    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report(results)


if __name__ == "__main__":
    main()
