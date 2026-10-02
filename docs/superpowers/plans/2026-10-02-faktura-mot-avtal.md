# Faktura mot avtal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A spike that checks a supplier invoice against its contract (wrong price, price rise beyond the index clause, billing outside the contract period) with zero silent errors, plus a CLI the operator can run in concierge customer calls.

**Architecture:** A new package `src/contract_tracker/invoices/`. Two new `claude -p` calls read the contract's price terms and the invoice, and the model proposes which contract price line each invoice line belongs to. Pure Python code does all arithmetic: index adjustment from a local table of real SCB values, price comparison and the period check against the existing date engine. A gate sends anything uncertain to review. The validated deadline prompt is not touched.

**Tech Stack:** Python 3.14, Pydantic 2 (`Decimal` amounts), python-dateutil, pypdf, `claude -p` via the existing CLI call, pytest, mypy --strict.

**Spec:** `docs/superpowers/specs/2026-10-02-faktura-mot-avtal-design.md`

**Conventions for every task:**
- Run commands from `~/contract-tracker` using `.venv/bin/python`, `.venv/bin/pytest` and `.venv/bin/mypy`.
- After every GREEN step, also run `.venv/bin/mypy src tests scripts`. It must report no issues (strict mode is set in `pyproject.toml`).
- Money is always `Decimal`, never `float`.
- Customer-facing and operator-facing strings (findings, problems, report) are in Swedish. Code, comments and commit messages are in English.
- Commit messages explain *why*. End every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Stage files by name, never `git add -A`.

---

## File structure

| File | Responsibility |
|---|---|
| `src/contract_tracker/extraction.py` (modify) | Split out `run_claude_cli()` and `parse_structured_output()` so any schema and prompt can use the same `claude -p` call |
| `src/contract_tracker/review_gate.py` (modify) | Split out `extraction_problems()` and `valid_terms()` so the invoice gate can reuse the deadline-term checks without the "deadline has passed" check |
| `src/contract_tracker/invoices/__init__.py` | Empty package marker |
| `src/contract_tracker/invoices/price_models.py` | `PriceLine`, `Indexation`, `PriceTerms`, `InvoiceLine`, `InvoiceData` |
| `scripts/fetch_index.py` | Download KPI (1980=100) from SCB's open API into `data/index/SE_KPI.csv` |
| `data/index/SE_KPI.csv`, `data/index/SOURCES.md` | Real published index values and where they came from |
| `src/contract_tracker/invoices/index_source.py` | `IndexSource` protocol and `LocalIndexTable` |
| `src/contract_tracker/invoices/invoice_check.py` | Pure-code check: supplier, index, price per line, period |
| `src/contract_tracker/invoices/invoice_gate.py` | `assess()`: runs the check and collects every reason for review |
| `src/contract_tracker/invoices/price_extraction.py` | Price-term prompt and `PriceExtractor` |
| `src/contract_tracker/invoices/invoice_extraction.py` | Invoice prompt and `InvoiceExtractor` |
| `src/contract_tracker/invoices/__main__.py` | `python -m contract_tracker.invoices check ...` and the Swedish report |
| `corpus-invoices/` | Synthetic contract/invoice pairs with hand-written answer keys |
| `scripts/evaluate_invoices.py` | Run and score a corpus, save raw answers, `--report-only` |
| `corpus-invoices-blind/` | Blind pairs written by a subagent that has not seen the prompts or code |
| `docs/faktura-spike-resultat.md` | Results and decision |

The spec names the gate function `review(price_terms, invoice, result, contract_text)`. In this plan it is `assess(...)`. It also takes the deadline terms (`ExtractedTerms`) and runs the check itself, so the CLI and the evaluation script share one entry point instead of repeating the orchestration.

---

### Task 1: Generic `claude -p` call

**Files:**
- Modify: `src/contract_tracker/extraction.py`
- Test: `tests/test_extraction.py`

- [ ] **Step 1: Write the failing test** (append to `tests/test_extraction.py`)

```python
from pydantic import BaseModel

from contract_tracker.extraction import parse_structured_output


class Tiny(BaseModel):
    answer: str


def test_structured_output_parses_into_any_schema() -> None:
    stdout = json.dumps({"is_error": False, "result": "", "structured_output": {"answer": "ja"}})
    assert parse_structured_output(stdout, Tiny) == Tiny(answer="ja")
```

Put the two new imports at the top of the file with the other imports.

- [ ] **Step 2: Run the test to verify that it fails**

Run: `.venv/bin/pytest tests/test_extraction.py -v`
Expected: FAIL with `ImportError: cannot import name 'parse_structured_output'`

- [ ] **Step 3: Implement.** In `src/contract_tracker/extraction.py`, add `from pydantic import BaseModel, ValidationError` (replacing the current `from pydantic import ValidationError`) and replace `class ClaudeCliExtractor` and `def parse_claude_output` with:

```python
class ClaudeCliExtractor:
    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        # Runs through the Claude Code CLI on the subscription; external demos use ApiExtractor instead.
        return run_claude_cli(SYSTEM_PROMPT, build_user_content(contract_text, sender), ExtractedTerms)


def run_claude_cli[SchemaT: BaseModel](system_prompt: str, user_content: str, schema: type[SchemaT]) -> SchemaT:
    try:
        completed = subprocess.run(
            [
                "claude", "-p",
                "--model", MODEL,
                "--system-prompt", system_prompt,
                "--json-schema", json.dumps(schema.model_json_schema()),
                "--tools", "",
                "--strict-mcp-config",
                "--disable-slash-commands",
                "--setting-sources", "",
                "--no-session-persistence",
                "--output-format", "json",
            ],
            input=user_content,
            capture_output=True,
            text=True,
            check=True,
            timeout=CLI_TIMEOUT_SECONDS,
        )
        return parse_structured_output(completed.stdout, schema)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, RuntimeError, ValidationError) as error:
        raise ExtractionError(str(error)) from error


def parse_claude_output(stdout: str) -> ExtractedTerms:
    return parse_structured_output(stdout, ExtractedTerms)


def parse_structured_output[SchemaT: BaseModel](stdout: str, schema: type[SchemaT]) -> SchemaT:
    result = json.loads(stdout)
    if result.get("is_error"):
        raise RuntimeError(f"claude -p failed: {result.get('result')}")
    return schema.model_validate(result["structured_output"])
```

- [ ] **Step 4: Run all tests and the type check**

Run: `.venv/bin/pytest -q && .venv/bin/mypy src tests scripts`
Expected: all tests pass (the existing `parse_claude_output` tests are unchanged), and mypy reports `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/extraction.py tests/test_extraction.py
git commit -m "Let other schemas reuse the claude -p call so price and invoice extraction need no copy

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Reusable deadline-term checks in the gate

The invoice gate needs the quote, ambiguity, confidence and validation checks on `ExtractedTerms`, but not "first deadline has already passed": an expired contract is exactly where billing after the end shows up.

**Files:**
- Modify: `src/contract_tracker/review_gate.py`
- Test: `tests/test_review_gate.py`

- [ ] **Step 1: Write the failing tests** (append to `tests/test_review_gate.py`)

```python
from contract_tracker.review_gate import extraction_problems, valid_terms


def test_extraction_problems_ignore_passed_deadlines() -> None:
    expired = make_extracted(effective_date=date(2020, 1, 1), auto_renews=False, renewal_term_months=None,
                             notice_period=None)
    assert review(expired, SOURCE, TODAY).needs_review
    assert extraction_problems(expired, SOURCE) == []


def test_extraction_problems_report_invalid_terms() -> None:
    problems = extraction_problems(make_extracted(effective_date=None), SOURCE)
    assert any("effective_date" in problem for problem in problems)


def test_valid_terms_returns_none_for_invalid_terms() -> None:
    assert valid_terms(make_extracted(effective_date=None)) is None
    terms = valid_terms(make_extracted())
    assert terms is not None and terms.effective_date == date(2026, 1, 1)
```

Put the import at the top of the file next to the existing `review` import.

- [ ] **Step 2: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/test_review_gate.py -v`
Expected: FAIL with `ImportError: cannot import name 'extraction_problems'`

- [ ] **Step 3: Implement.** In `src/contract_tracker/review_gate.py`, replace `def review` with:

```python
def review(extracted: ExtractedTerms, source_text: str, today: date) -> ReviewDecision:
    reasons = extraction_problems(extracted, source_text)
    terms = valid_terms(extracted)
    if terms is not None:
        reasons.extend(plausibility_problems(terms, today))
    return ReviewDecision(reasons)


def extraction_problems(extracted: ExtractedTerms, source_text: str) -> list[str]:
    reasons: list[str] = []

    quote = extracted.termination_clause_quote
    if quote is not None and normalize_whitespace(quote) not in normalize_whitespace(source_text):
        reasons.append("termination_clause_quote not found verbatim in source text")

    reasons.extend(f"ambiguity reported: {ambiguity}" for ambiguity in extracted.ambiguities)

    if extracted.extraction_confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"extraction_confidence {extracted.extraction_confidence} below {CONFIDENCE_THRESHOLD}")

    try:
        ContractTerms.model_validate(extracted.model_dump())
    except ValidationError as error:
        for detail in error.errors():
            location = ".".join(str(part) for part in detail["loc"]) or "terms"
            reasons.append(f"{location}: {detail['msg']}")
    return reasons


def valid_terms(extracted: ExtractedTerms) -> ContractTerms | None:
    try:
        return ContractTerms.model_validate(extracted.model_dump())
    except ValidationError:
        return None
```

- [ ] **Step 4: Run all tests and the type check**

Run: `.venv/bin/pytest -q && .venv/bin/mypy src tests scripts`
Expected: all pass, mypy `Success`. The existing gate tests prove that `review()` behaves as before.

- [ ] **Step 5: Re-score the saved deadline evaluations** to prove that nothing moved (no Claude calls)

Run: `.venv/bin/python scripts/evaluate.py --report-only | tail -3`
Expected: `SILENT ERRORS: 0`, with the same gate precision and recall as in `docs/spike-resultat.md`.

- [ ] **Step 6: Commit**

```bash
git add src/contract_tracker/review_gate.py tests/test_review_gate.py
git commit -m "Expose the deadline-term checks without the passed-deadline check, which invoice checks must skip

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Price and invoice models

**Files:**
- Create: `src/contract_tracker/invoices/__init__.py` (empty)
- Create: `src/contract_tracker/invoices/price_models.py`
- Create: `tests/invoices/__init__.py` (empty)
- Test: `tests/invoices/test_price_models.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/invoices/test_price_models.py
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from contract_tracker.invoices.price_models import InvoiceData, PriceTerms

PRICE_TERMS: dict[str, Any] = {
    "supplier_name": "Städbolaget Glans AB",
    "supplier_org_number": "559900-0001",
    "price_lines": [{"description": "Lokalvård", "amount": "14500.00", "currency": "SEK", "unit": "month",
                     "quote": "Avgiften är 14 500 kronor per månad."}],
    "indexation": {"series": "SE_KPI", "index_name": "KPI (1980=100)", "method": "stepwise", "base_year": None,
                   "base_month": None, "comparison_month": 1, "comparison_year_offset": 0,
                   "first_adjustment_date": "2023-04-01", "cap_percent": "3", "floor_percent": "0",
                   "quote": "Avgiften justeras årligen."},
    "ambiguities": [],
    "notes": [],
    "extraction_confidence": 0.95,
}


def test_amounts_arrive_as_strings_and_become_decimals() -> None:
    terms = PriceTerms.model_validate(PRICE_TERMS)
    assert terms.price_lines[0].amount == Decimal("14500.00")
    assert terms.indexation is not None and terms.indexation.cap_percent == Decimal("3")


def test_schema_sends_amounts_as_strings() -> None:
    schema = PriceTerms.model_json_schema()
    amount = schema["$defs"]["PriceLine"]["properties"]["amount"]
    assert amount["type"] == "string"


def test_swedish_number_format_is_rejected() -> None:
    broken = {**PRICE_TERMS, "price_lines": [{**PRICE_TERMS["price_lines"][0], "amount": "14 500,00"}]}
    with pytest.raises(ValidationError):
        PriceTerms.model_validate(broken)


def test_invoice_lines_carry_the_proposed_contract_line() -> None:
    invoice = InvoiceData.model_validate({
        "supplier_name": "Städbolaget Glans AB", "supplier_org_number": None, "invoice_number": "1001",
        "invoice_date": "2026-03-01", "period_start": "2026-03-01", "period_end": "2026-03-31", "currency": "SEK",
        "lines": [{"description": "Städning mars", "quantity": None, "unit_price": None, "amount": "14935.00",
                   "contract_line": 0, "match_certain": True}],
        "ambiguities": [], "extraction_confidence": 0.9,
    })
    assert invoice.lines[0].amount == Decimal("14935.00")
    assert invoice.lines[0].contract_line == 0
```

- [ ] **Step 2: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/invoices -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'contract_tracker.invoices'`

- [ ] **Step 3: Implement**

```python
# src/contract_tracker/invoices/price_models.py
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, WithJsonSchema

# Sent to the model as strings so amounts never pass through binary floating point.
Money = Annotated[
    Decimal,
    WithJsonSchema({"type": "string", "description": "Decimal number with a dot and no thousands separator, e.g. 4200.00"}),
]
Percent = Annotated[
    Decimal,
    WithJsonSchema({"type": "string", "description": "Percentage as a decimal number with a dot, e.g. 3 or 2.5"}),
]
PriceUnit = Literal["month", "quarter", "year", "hour", "item", "one_off"]
IndexSeries = Literal["SE_KPI", "SE_KPIF", "OTHER"]


class PriceLine(BaseModel):
    description: str = Field(description="What the price is for, as named in the contract.")
    amount: Money = Field(description="Price excluding VAT, exactly as stated in the contract.")
    currency: str = Field(description="ISO 4217 currency code, e.g. SEK or EUR.")
    unit: PriceUnit = Field(
        description="month, quarter or year for fixed fees; hour or item for unit prices; one_off for single payments."
    )
    quote: str = Field(description="Verbatim quote of the passage that states this price.")


class Indexation(BaseModel):
    series: IndexSeries = Field(
        description="SE_KPI for the Swedish consumer price index KPI (1980=100), SE_KPIF for KPIF, OTHER for any other index."
    )
    index_name: str = Field(description="The index as the contract names it.")
    method: Literal["stepwise", "from_base"] = Field(
        description=(
            "stepwise when each adjustment uses the change between two comparison months one year apart; "
            "from_base when every adjustment compares with one fixed base month."
        )
    )
    base_year: int | None = Field(description="Year of the fixed base month for from_base. Null for stepwise.")
    base_month: int | None = Field(ge=1, le=12, description="Fixed base month (1-12) for from_base. Null for stepwise.")
    comparison_month: int | None = Field(ge=1, le=12, description="Month (1-12) whose index value an adjustment uses.")
    comparison_year_offset: int | None = Field(
        description="Year of the comparison month relative to the year of the adjustment, e.g. -1 for the year before."
    )
    first_adjustment_date: date | None = Field(description="First date prices change. Later adjustments are yearly.")
    cap_percent: Percent | None = Field(description="Largest increase per adjustment in percent. Null if none.")
    floor_percent: Percent | None = Field(
        description="Smallest change per adjustment in percent; 0 when prices may not fall. Null if none."
    )
    quote: str = Field(description="Verbatim quote of the indexation clause.")


class PriceTerms(BaseModel):
    """Schema sent to the model. Required fields are nullable without default so the model must answer null
    explicitly instead of guessing."""

    supplier_name: str | None = Field(description="Legal name of the party that is paid and sends the invoices.")
    supplier_org_number: str | None = Field(description="The supplier's organisation or company number as written.")
    price_lines: list[PriceLine] = Field(description="Recurring fees and agreed unit prices. Empty if none are stated.")
    indexation: Indexation | None = Field(description="Price adjustment by a published index. Null if none.")
    ambiguities: list[str] = Field(
        description="Price terms needed to check invoices that the contract leaves unclear or contradictory, in Swedish."
    )
    notes: list[str] = Field(description="At most three short reservations in Swedish that do not affect prices.")
    extraction_confidence: float = Field(ge=0, le=1, description="Your confidence that every field is correct.")


class InvoiceLine(BaseModel):
    description: str = Field(description="The line text on the invoice.")
    quantity: Money | None = Field(description="Quantity as stated, e.g. hours. Null if not stated.")
    unit_price: Money | None = Field(description="Price per unit excluding VAT as stated. Null if not stated.")
    amount: Money = Field(description="Line total excluding VAT as stated.")
    contract_line: int | None = Field(
        description="Number of the contract price line this invoice line charges for. Null if none covers it."
    )
    match_certain: bool = Field(description="False if more than one price line could fit or you are unsure.")


class InvoiceData(BaseModel):
    supplier_name: str | None = Field(description="Legal name of the invoice issuer.")
    supplier_org_number: str | None = Field(description="The issuer's organisation or company number as written.")
    invoice_number: str | None
    invoice_date: date | None
    period_start: date | None = Field(description="First day of the service period the invoice charges for.")
    period_end: date | None = Field(description="Last day of the service period the invoice charges for.")
    currency: str | None = Field(description="ISO 4217 currency code of the invoice amounts.")
    lines: list[InvoiceLine] = Field(description="Charged lines, without VAT, rounding or total lines.")
    ambiguities: list[str] = Field(
        description="Places where the invoice leaves the period, amounts or supplier unclear or contradictory, in Swedish."
    )
    extraction_confidence: float = Field(ge=0, le=1, description="Your confidence that every field is correct.")
```

- [ ] **Step 4: Run the tests and the type check**

Run: `.venv/bin/pytest tests/invoices -v && .venv/bin/mypy src tests scripts`
Expected: 4 passed, mypy `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/invoices/__init__.py src/contract_tracker/invoices/price_models.py tests/invoices/__init__.py tests/invoices/test_price_models.py
git commit -m "Model price terms and invoices with Decimal amounts so no check ever rounds through floats

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Real KPI values from SCB

The index values must be real published values. Never type them by hand or from memory.

**Files:**
- Create: `scripts/fetch_index.py`
- Create: `data/index/SE_KPI.csv`, `data/index/SOURCES.md` (written by the script)

- [ ] **Step 1: Write the script**

```python
# scripts/fetch_index.py
"""Download Swedish KPI (1980=100) monthly values from SCB's open PxWeb API into data/index/SE_KPI.csv."""
import csv
import json
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TABLE_URL = "https://api.scb.se/OV0104/v1/doris/sv/ssd/START/PR/PR0101/PR0101A/KPItotM"
OUTPUT = ROOT / "data" / "index" / "SE_KPI.csv"
SOURCES = ROOT / "data" / "index" / "SOURCES.md"


def fetch_json(url: str, payload: dict[str, Any] | None = None) -> Any:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def main() -> None:
    metadata = fetch_json(TABLE_URL)
    variables = {variable["code"]: variable for variable in metadata["variables"]}
    contents = variables["ContentsCode"]
    matches = [
        (code, text) for code, text in zip(contents["values"], contents["valueTexts"]) if "1980=100" in text
    ]
    if len(matches) != 1:
        raise SystemExit(f"Expected one KPI 1980=100 series, found: {contents['valueTexts']}")
    [(content_code, content_text)] = matches

    data = fetch_json(TABLE_URL, {
        "query": [
            {"code": "ContentsCode", "selection": {"filter": "item", "values": [content_code]}},
            {"code": "Tid", "selection": {"filter": "item", "values": variables["Tid"]["values"]}},
        ],
        "response": {"format": "json"},
    })
    rows = []
    for entry in data["data"]:
        year, month = entry["key"][-1].split("M")
        value = entry["values"][0]
        if value not in ("..", ""):
            rows.append((int(year), int(month), value))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["year", "month", "value"])
        writer.writerows(sorted(rows))
    SOURCES.write_text(
        "# Indexkällor\n\n"
        f"- `SE_KPI.csv`: SCB, {metadata['title']}, serie \"{content_text}\" ({content_code}).\n"
        f"  Hämtad {date.today().isoformat()} från {TABLE_URL}. {len(rows)} månader, "
        f"senaste {rows[-1][0]}-{rows[-1][1]:02d} ({sorted(rows)[-1][2]}).\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(rows)} months to {OUTPUT}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Run it**

Run: `.venv/bin/python scripts/fetch_index.py`
Expected: `Wrote <N> months to .../data/index/SE_KPI.csv`, where N is over 500 (the series starts in 1980).

If the request fails because the sandbox blocks network access, ask the user to allow it. If SCB answers 404, or the variable codes differ, open `TABLE_URL` in a browser, find the table "Konsumentprisindex (KPI), fastställda tal (1980=100)" and correct `TABLE_URL` or the codes. Do not fill the CSV by hand.

- [ ] **Step 3: Sanity-check the data by eye**

Run: `head -3 data/index/SE_KPI.csv && grep -E '^(2022,1|2023,1|2023,10|2024,10|2025,10),' data/index/SE_KPI.csv && cat data/index/SOURCES.md`
Expected: a `year,month,value` header, values in the 300s–400s for 2022–2025, and SOURCES.md naming SCB, the series and today's date. January 2023 should be roughly 11–12 % above January 2022 (the 2022 inflation spike). If it is not, the wrong series was downloaded.

- [ ] **Step 4: Type check and commit**

Run: `.venv/bin/mypy src tests scripts`
Expected: `Success`.

```bash
git add scripts/fetch_index.py data/index/SE_KPI.csv data/index/SOURCES.md
git commit -m "Store real SCB KPI values with their source so index checks never rest on typed-in numbers

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Index source

**Files:**
- Create: `src/contract_tracker/invoices/index_source.py`
- Test: `tests/invoices/test_index_source.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/invoices/test_index_source.py
from decimal import Decimal
from pathlib import Path

from contract_tracker.invoices.index_source import LocalIndexTable


def write_table(directory: Path) -> None:
    (directory / "SE_KPI.csv").write_text("year,month,value\n2024,10,415.93\n2025,10,419.12\n", encoding="utf-8")


def test_value_is_read_as_decimal(tmp_path: Path) -> None:
    write_table(tmp_path)
    assert LocalIndexTable(tmp_path).value("SE_KPI", 2024, 10) == Decimal("415.93")


def test_missing_month_is_none(tmp_path: Path) -> None:
    write_table(tmp_path)
    assert LocalIndexTable(tmp_path).value("SE_KPI", 2026, 10) is None


def test_unknown_series_is_none(tmp_path: Path) -> None:
    write_table(tmp_path)
    assert LocalIndexTable(tmp_path).value("SE_KPIF", 2024, 10) is None


def test_default_directory_holds_the_committed_kpi_table() -> None:
    assert LocalIndexTable().value("SE_KPI", 2023, 10) is not None
```

The values in `write_table` are test fixtures for a temporary directory, not real index values.

- [ ] **Step 2: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/invoices/test_index_source.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement**

```python
# src/contract_tracker/invoices/index_source.py
import csv
from decimal import Decimal
from pathlib import Path
from typing import Protocol

INDEX_DIRECTORY = Path(__file__).resolve().parents[3] / "data" / "index"


class IndexSource(Protocol):
    def value(self, series: str, year: int, month: int) -> Decimal | None: ...


class LocalIndexTable:
    """Published index values stored as data/index/<series>.csv with columns year,month,value."""

    def __init__(self, directory: Path = INDEX_DIRECTORY) -> None:
        self.directory = directory
        self.tables: dict[str, dict[tuple[int, int], Decimal]] = {}

    def value(self, series: str, year: int, month: int) -> Decimal | None:
        if series not in self.tables:
            self.tables[series] = self.load(series)
        return self.tables[series].get((year, month))

    def load(self, series: str) -> dict[tuple[int, int], Decimal]:
        path = self.directory / f"{series}.csv"
        if not path.exists():
            return {}
        with path.open(encoding="utf-8", newline="") as file:
            return {(int(row["year"]), int(row["month"])): Decimal(row["value"]) for row in csv.DictReader(file)}
```

- [ ] **Step 4: Run the tests and the type check**

Run: `.venv/bin/pytest tests/invoices -v && .venv/bin/mypy src tests scripts`
Expected: all pass, mypy `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/invoices/index_source.py tests/invoices/test_index_source.py
git commit -m "Read index values behind an interface so other countries' series can plug in later

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Index arithmetic

**Files:**
- Create: `src/contract_tracker/invoices/invoice_check.py`
- Create: `tests/invoices/helpers.py`
- Test: `tests/invoices/test_index_arithmetic.py`

- [ ] **Step 1: Write the shared test helpers**

```python
# tests/invoices/helpers.py
from datetime import date
from decimal import Decimal
from typing import Any

from contract_tracker.invoices.price_models import Indexation, InvoiceData, InvoiceLine, PriceLine, PriceTerms
from contract_tracker.models import ContractTerms, NoticePeriod

FEE_QUOTE = "Avgiften är 14 500 kronor per månad exklusive moms."
INDEX_QUOTE = "Avgiften justeras årligen med förändringen av KPI."


class FakeIndex:
    def __init__(self, values: dict[tuple[int, int], str]) -> None:
        self.values = {key: Decimal(value) for key, value in values.items()}

    def value(self, series: str, year: int, month: int) -> Decimal | None:
        return self.values.get((year, month)) if series == "SE_KPI" else None


def price_line(amount: str = "14500.00", unit: str = "month", currency: str = "SEK", quote: str = FEE_QUOTE) -> PriceLine:
    return PriceLine.model_validate(
        {"description": "Lokalvård", "amount": amount, "currency": currency, "unit": unit, "quote": quote}
    )


def indexation(**overrides: Any) -> Indexation:
    values: dict[str, Any] = {
        "series": "SE_KPI", "index_name": "KPI (1980=100)", "method": "stepwise", "base_year": None,
        "base_month": None, "comparison_month": 10, "comparison_year_offset": -1,
        "first_adjustment_date": date(2025, 1, 1), "cap_percent": None, "floor_percent": None,
        "quote": INDEX_QUOTE,
    }
    return Indexation.model_validate({**values, **overrides})


def price_terms(lines: list[PriceLine] | None = None, index: Indexation | None = None, **overrides: Any) -> PriceTerms:
    values: dict[str, Any] = {
        "supplier_name": "Städbolaget Glans AB", "supplier_org_number": "559900-0001",
        "price_lines": [price_line()] if lines is None else lines, "indexation": index,
        "ambiguities": [], "notes": [], "extraction_confidence": 0.95,
    }
    return PriceTerms.model_validate({**values, **overrides})


def invoice_line(amount: str, contract_line: int | None = 0, quantity: str | None = None,
                 unit_price: str | None = None, certain: bool = True) -> InvoiceLine:
    return InvoiceLine.model_validate({
        "description": "Städning", "quantity": quantity, "unit_price": unit_price, "amount": amount,
        "contract_line": contract_line, "match_certain": certain,
    })


def invoice(lines: list[InvoiceLine], start: date | None = date(2026, 3, 1), end: date | None = date(2026, 3, 31),
            **overrides: Any) -> InvoiceData:
    values: dict[str, Any] = {
        "supplier_name": "Städbolaget Glans AB", "supplier_org_number": "559900-0001", "invoice_number": "1001",
        "invoice_date": date(2026, 3, 1), "period_start": start, "period_end": end, "currency": "SEK",
        "lines": lines, "ambiguities": [], "extraction_confidence": 0.95,
    }
    return InvoiceData.model_validate({**values, **overrides})


def contract_terms(**overrides: Any) -> ContractTerms:
    values: dict[str, Any] = {
        "counterparty_name": "Städbolaget Glans AB", "effective_date": date(2024, 1, 1), "initial_term_months": 36,
        "notice_period": NoticePeriod(value=3, unit="months"), "auto_renews": True, "renewal_term_months": 12,
        "termination_clause_quote": "Q", "financial_milestones": [], "extension_option": None, "open_ended": False,
        "extraction_confidence": 0.95,
    }
    return ContractTerms.model_validate({**values, **overrides})
```

- [ ] **Step 2: Write the failing tests**

The index values here are made-up round numbers so that the expected results can be checked by hand.

```python
# tests/invoices/test_index_arithmetic.py
from datetime import date
from decimal import Decimal

import pytest

from contract_tracker.invoices.invoice_check import CannotDecide, adjustment_dates, allowed_unit_price
from tests.invoices.helpers import FakeIndex, indexation, price_line

YEARLY = FakeIndex({(2023, 10): "400", (2024, 10): "410", (2025, 10): "418.2"})
LINE = price_line(amount="1000", unit="year")


def test_adjustments_are_yearly_from_the_first_date() -> None:
    assert adjustment_dates(indexation(), date(2026, 3, 1)) == [date(2025, 1, 1), date(2026, 1, 1)]


def test_no_indexation_keeps_the_contract_price() -> None:
    assert allowed_unit_price(LINE, None, YEARLY, date(2026, 3, 1)) == Decimal("1000")


def test_before_the_first_adjustment_the_contract_price_applies() -> None:
    assert allowed_unit_price(LINE, indexation(), YEARLY, date(2024, 12, 31)) == Decimal("1000")


def test_stepwise_compounds_each_years_change() -> None:
    # 1000 * 410/400 = 1025, then 1025 * 418.2/410 = 1045.5
    assert allowed_unit_price(LINE, indexation(), YEARLY, date(2026, 1, 1)) == Decimal("1045.5")


def test_cap_limits_each_adjustment() -> None:
    steep = FakeIndex({(2023, 10): "400", (2024, 10): "440"})
    capped = indexation(cap_percent="3")
    assert allowed_unit_price(LINE, capped, steep, date(2025, 6, 1)) == Decimal("1030")


def test_floor_zero_stops_prices_from_falling() -> None:
    falling = FakeIndex({(2023, 10): "400", (2024, 10): "390"})
    assert allowed_unit_price(LINE, indexation(floor_percent="0"), falling, date(2025, 6, 1)) == Decimal("1000")


def test_from_base_always_compares_with_the_base_month() -> None:
    base = FakeIndex({(2023, 11): "400", (2024, 11): "408", (2025, 11): "416"})
    from_base = indexation(method="from_base", base_year=2023, base_month=11, comparison_month=11)
    assert allowed_unit_price(LINE, from_base, base, date(2026, 2, 1)) == Decimal("1040")


def test_missing_index_value_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="2026-10"):
        allowed_unit_price(LINE, indexation(), YEARLY, date(2027, 1, 1))


def test_other_index_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="Avfallsindex"):
        allowed_unit_price(LINE, indexation(series="OTHER", index_name="Avfallsindex A12:1"), YEARLY, date(2026, 1, 1))


def test_missing_comparison_month_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="jämförelsemånad"):
        allowed_unit_price(LINE, indexation(comparison_month=None), YEARLY, date(2026, 1, 1))


def test_from_base_without_base_month_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="basmånad"):
        allowed_unit_price(LINE, indexation(method="from_base"), YEARLY, date(2026, 1, 1))


def test_missing_first_adjustment_cannot_be_decided() -> None:
    with pytest.raises(CannotDecide, match="första justeringsdag"):
        adjustment_dates(indexation(first_adjustment_date=None), date(2026, 1, 1))
```

`tests/` already has an `__init__.py`, so `from tests.invoices.helpers import ...` resolves when pytest runs from the repo root. If it does not resolve, add `pythonpath = ["."]` under `[tool.pytest.ini_options]` in `pyproject.toml`.

- [ ] **Step 3: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/invoices/test_index_arithmetic.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'contract_tracker.invoices.invoice_check'`

- [ ] **Step 4: Implement the index part of `invoice_check.py`**

```python
# src/contract_tracker/invoices/invoice_check.py
from datetime import date
from decimal import Decimal

from dateutil.relativedelta import relativedelta

from contract_tracker.invoices.index_source import IndexSource
from contract_tracker.invoices.price_models import Indexation, PriceLine


class CannotDecide(Exception):
    """The documents do not support a safe answer. The message says why, in Swedish."""


def adjustment_dates(indexation: Indexation, until: date) -> list[date]:
    first = indexation.first_adjustment_date
    if first is None:
        raise CannotDecide("indexklausulen saknar första justeringsdag")
    dates: list[date] = []
    while (adjustment := first + relativedelta(years=len(dates))) <= until:
        dates.append(adjustment)
    return dates


def allowed_unit_price(line: PriceLine, indexation: Indexation | None, index_source: IndexSource, on: date) -> Decimal:
    if indexation is None:
        return line.amount
    if indexation.series == "OTHER":
        raise CannotDecide(f"indexet {indexation.index_name} finns inte i vår indextabell")
    if indexation.comparison_month is None or indexation.comparison_year_offset is None:
        raise CannotDecide("indexklausulen saknar jämförelsemånad")
    base_value: Decimal | None = None
    if indexation.method == "from_base":
        if indexation.base_year is None or indexation.base_month is None:
            raise CannotDecide("indexklausulen saknar basmånad")
        base_value = index_value(index_source, indexation.series, indexation.base_year, indexation.base_month)

    price = line.amount
    for adjustment in adjustment_dates(indexation, on):
        comparison_year = adjustment.year + indexation.comparison_year_offset
        current = index_value(index_source, indexation.series, comparison_year, indexation.comparison_month)
        if base_value is None:
            previous = index_value(index_source, indexation.series, comparison_year - 1, indexation.comparison_month)
            candidate = price * current / previous
        else:
            candidate = line.amount * current / base_value
        price = clamp(candidate, price, indexation)
    return price


def clamp(candidate: Decimal, previous: Decimal, indexation: Indexation) -> Decimal:
    # Caps and floors limit each adjustment, so they are measured from the previous allowed price.
    if indexation.cap_percent is not None:
        candidate = min(candidate, previous * (1 + indexation.cap_percent / 100))
    if indexation.floor_percent is not None:
        candidate = max(candidate, previous * (1 + indexation.floor_percent / 100))
    return candidate


def index_value(index_source: IndexSource, series: str, year: int, month: int) -> Decimal:
    value = index_source.value(series, year, month)
    if value is None:
        raise CannotDecide(f"indexvärdet för {series} {year}-{month:02d} saknas eller är inte publicerat")
    return value
```

- [ ] **Step 5: Run the tests and the type check**

Run: `.venv/bin/pytest tests/invoices -v && .venv/bin/mypy src tests scripts`
Expected: all pass, mypy `Success`.

- [ ] **Step 6: Commit**

```bash
git add src/contract_tracker/invoices/invoice_check.py tests/invoices/helpers.py tests/invoices/test_index_arithmetic.py
git commit -m "Compute allowed prices adjustment by adjustment so caps and floors apply the way contracts state them

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Price check per invoice line

**Files:**
- Modify: `src/contract_tracker/invoices/invoice_check.py`
- Test: `tests/invoices/test_price_check.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/invoices/test_price_check.py
from datetime import date
from decimal import Decimal

from contract_tracker.invoices.invoice_check import check, money
from tests.invoices.helpers import (
    FakeIndex, contract_terms, indexation, invoice, invoice_line, price_line, price_terms,
)

NO_INDEX = FakeIndex({})
CONTRACT = contract_terms()


def test_correct_monthly_fee_is_within_the_contract() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14500.00")]), NO_INDEX, None)
    assert result.problems == []
    assert [finding.kind for finding in result.findings] == ["price_ok"]


def test_higher_monthly_fee_is_a_price_finding() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14900.00")]), NO_INDEX, None)
    [finding] = result.findings
    assert finding.kind == "price"
    assert finding.invoice_line == 0
    assert finding.allowed == Decimal("14500.00")
    assert finding.difference == Decimal("400.00")
    assert finding.quote == price_terms().price_lines[0].quote


def test_rounding_below_one_krona_is_not_a_finding() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14500.80")]), NO_INDEX, None)
    assert [finding.kind for finding in result.findings] == ["price_ok"]


def test_lower_price_is_not_a_finding() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14000.00")]), NO_INDEX, None)
    assert [finding.kind for finding in result.findings] == ["price_ok"]


def test_yearly_fee_is_scaled_to_a_quarterly_invoice() -> None:
    terms = price_terms([price_line(amount="168000.00", unit="year")])
    quarter = invoice([invoice_line("42000.00")], start=date(2026, 1, 1), end=date(2026, 3, 31))
    result = check(terms, CONTRACT, quarter, NO_INDEX, None)
    assert result.findings[0].kind == "price_ok"
    assert result.findings[0].allowed == Decimal("42000.00")


def test_hourly_rate_compares_the_unit_price() -> None:
    terms = price_terms([price_line(), price_line(amount="450.00", unit="hour")])
    lines = [invoice_line("14500.00"), invoice_line("3120.00", contract_line=1, quantity="6", unit_price="520.00")]
    result = check(terms, CONTRACT, invoice(lines), NO_INDEX, None)
    finding = result.findings[1]
    assert finding.kind == "price"
    assert finding.difference == Decimal("420.00")


def test_overbilled_hourly_total_is_a_price_finding() -> None:
    terms = price_terms([price_line(amount="450.00", unit="hour")])
    result = check(terms, CONTRACT, invoice([invoice_line("3600.00", quantity="6", unit_price="450.00")]), NO_INDEX, None)
    [finding] = result.findings
    assert finding.kind == "price"
    assert finding.difference == Decimal("900.00")


def test_hourly_line_without_unit_price_cannot_be_decided() -> None:
    terms = price_terms([price_line(amount="450.00", unit="hour")])
    result = check(terms, CONTRACT, invoice([invoice_line("3120.00")]), NO_INDEX, None)
    assert any("á-pris" in problem for problem in result.problems)


def test_line_outside_the_contract_is_reported_not_accused() -> None:
    lines = [invoice_line("14500.00"), invoice_line("3200.00", contract_line=None)]
    result = check(price_terms(), CONTRACT, invoice(lines), NO_INDEX, None)
    assert [finding.kind for finding in result.findings] == ["price_ok", "unmatched_line"]
    assert result.problems == []


def test_uncertain_line_match_cannot_be_decided() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("14500.00", certain=False)]), NO_INDEX, None)
    assert any("osäker koppling" in problem for problem in result.problems)


def test_other_currency_cannot_be_decided() -> None:
    result = check(price_terms(), CONTRACT, invoice([invoice_line("1200.00")], currency="EUR"), NO_INDEX, None)
    assert any("EUR" in problem for problem in result.problems)


def test_partial_month_cannot_be_decided() -> None:
    partial = invoice([invoice_line("7250.00")], start=date(2026, 3, 15), end=date(2026, 4, 14))
    result = check(price_terms(), CONTRACT, partial, NO_INDEX, None)
    assert any("delperiod" in problem for problem in result.problems)


def test_period_spanning_an_adjustment_cannot_be_decided() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2026, 1, 1)))
    spanning = invoice([invoice_line("43500.00")], start=date(2025, 12, 1), end=date(2026, 2, 28))
    index = FakeIndex({(2024, 10): "400", (2025, 10): "410"})
    result = check(terms, CONTRACT, spanning, index, None)
    assert any("indexjustering" in problem for problem in result.problems)


def test_indexed_price_is_the_ceiling() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2026, 1, 1)))
    index = FakeIndex({(2024, 10): "400", (2025, 10): "410"})
    result = check(terms, CONTRACT, invoice([invoice_line("15225.00")]), index, None)
    [finding] = result.findings
    assert finding.allowed == Decimal("14862.50")
    assert finding.difference == Decimal("362.50")


def test_small_difference_on_an_indexed_line_goes_to_review() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2026, 1, 1)))
    index = FakeIndex({(2024, 10): "400", (2025, 10): "410"})
    # Allowed 14 862,50. Band = (14 862.5 × 0.0005 + 1) × 1 adjustment = 8,43, so 5 kr over is not an accusation.
    result = check(terms, CONTRACT, invoice([invoice_line("14867.50")]), index, None)
    assert any("avrundad indexförändring" in problem for problem in result.problems)


def test_first_adjustment_before_the_contract_start_cannot_be_decided() -> None:
    terms = price_terms(index=indexation(first_adjustment_date=date(2023, 1, 1)))
    index = FakeIndex({(2022, 10): "380", (2023, 10): "400", (2024, 10): "410", (2025, 10): "418.2"})
    result = check(terms, CONTRACT, invoice([invoice_line("14500.00")]), index, None)
    assert any("första justering" in problem for problem in result.problems)


def test_supplier_matches_on_org_number() -> None:
    other = invoice([invoice_line("14500.00")], supplier_org_number="556677-8899")
    assert any("leverantören" in problem for problem in check(price_terms(), CONTRACT, other, NO_INDEX, None).problems)


def test_supplier_name_ignores_case_and_company_form() -> None:
    renamed = invoice([invoice_line("14500.00")], supplier_name="STÄDBOLAGET GLANS AKTIEBOLAG", supplier_org_number=None)
    assert check(price_terms(), CONTRACT, renamed, NO_INDEX, None).problems == []


def test_money_is_written_the_swedish_way() -> None:
    assert money(Decimal("4288.2"), "SEK") == "4 288,20 SEK"
```

- [ ] **Step 2: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/invoices/test_price_check.py -v`
Expected: FAIL with `ImportError: cannot import name 'check'`

- [ ] **Step 3: Implement.** Add to `src/contract_tracker/invoices/invoice_check.py`. Merge the imports into the existing import block at the top:

```python
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from dateutil.relativedelta import relativedelta

from contract_tracker.invoices.index_source import IndexSource
from contract_tracker.invoices.price_models import Indexation, InvoiceData, InvoiceLine, PriceLine, PriceTerms
from contract_tracker.models import ContractTerms

TOLERANCE = Decimal("1.00")
# SCB publishes the yearly change rounded to 0.1 percentage points, and suppliers often round prices to whole
# kronor, so each adjustment may legitimately land up to 0.05 % plus 1 krona above the exact index ratio.
INDEX_ROUNDING = Decimal("0.0005")
MONTHS_PER_UNIT = {"month": 1, "quarter": 3, "year": 12}
COMPANY_FORMS = {"ab", "aktiebolag", "ltd", "limited", "inc", "publ"}


@dataclass(frozen=True)
class Finding:
    kind: Literal["price", "price_ok", "period", "unmatched_line"]
    invoice_line: int | None
    invoiced: Decimal | None
    allowed: Decimal | None
    difference: Decimal | None
    explanation: str
    quote: str | None = None


@dataclass(frozen=True)
class CheckResult:
    findings: list[Finding] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
```

Then, below the index functions from Task 6:

```python
def check(
    price_terms: PriceTerms,
    contract_terms: ContractTerms,
    invoice: InvoiceData,
    index_source: IndexSource,
    terminated_per: date | None,
) -> CheckResult:
    problems = supplier_problems(price_terms, invoice)
    first_adjustment = price_terms.indexation.first_adjustment_date if price_terms.indexation else None
    if first_adjustment is not None and first_adjustment <= contract_terms.effective_date:
        problems.append("indexklausulens första justering ligger inte efter avtalets start")
    start, end, currency = invoice.period_start, invoice.period_end, invoice.currency
    if start is None or end is None:
        return CheckResult(problems=[*problems, "fakturan anger ingen period"])
    if currency is None:
        return CheckResult(problems=[*problems, "fakturan anger ingen valuta"])

    findings: list[Finding] = []
    for number, line in enumerate(invoice.lines):
        try:
            findings.append(line_check(number, line, price_terms, start, end, currency, index_source))
        except CannotDecide as reason:
            problems.append(f"rad {number + 1}: {reason}")
    return CheckResult(findings, problems)


def line_check(
    number: int,
    line: InvoiceLine,
    price_terms: PriceTerms,
    start: date,
    end: date,
    currency: str,
    index_source: IndexSource,
) -> Finding:
    if line.contract_line is None:
        explanation = f"Raden \"{line.description}\" finns inte i avtalet. Kontrollera om den är beställd."
        return Finding("unmatched_line", number, line.amount, None, None, explanation)
    if not line.match_certain:
        raise CannotDecide(f"osäker koppling av \"{line.description}\" till avtalet")
    if not 0 <= line.contract_line < len(price_terms.price_lines):
        raise CannotDecide(f"\"{line.description}\" är kopplad till en avtalsrad som inte finns")
    contract_line = price_terms.price_lines[line.contract_line]
    if currency != contract_line.currency:
        raise CannotDecide(f"fakturan är i {currency} men avtalet i {contract_line.currency}")
    indexation = price_terms.indexation
    if indexation is not None and any(start < adjustment for adjustment in adjustment_dates(indexation, end)):
        raise CannotDecide("fakturaperioden spänner över en indexjustering")

    unit_price = allowed_unit_price(contract_line, indexation, index_source, start)
    if contract_line.unit in MONTHS_PER_UNIT:
        months = whole_months(start, end)
        if months is None:
            raise CannotDecide("fakturan avser en delperiod")
        multiplier = Decimal(months) / MONTHS_PER_UNIT[contract_line.unit]
    elif contract_line.unit == "one_off":
        multiplier = Decimal(1)
    else:
        if line.unit_price is None or line.quantity is None:
            raise CannotDecide(f"\"{line.description}\" saknar á-pris eller antal")
        multiplier = line.quantity

    allowed = to_cents(unit_price * multiplier)
    # The stated line total, not unit price × quantity, so an overbilled total is caught as well.
    invoiced = line.amount
    difference = to_cents(invoiced - allowed)
    adjustments = len(adjustment_dates(indexation, start)) if indexation is not None else 0
    rounding_band = to_cents((unit_price * INDEX_ROUNDING + 1) * adjustments * multiplier)
    if TOLERANCE < difference <= rounding_band:
        raise CannotDecide("skillnaden är så liten att den kan bero på avrundad indexförändring")
    indexed = f" Tillåtet pris inkluderar indexjustering enligt {indexation.index_name}." if indexation else ""
    if difference <= TOLERANCE:
        explanation = f"\"{line.description}\": fakturerat {money(invoiced, currency)}, tillåtet {money(allowed, currency)}.{indexed}"
        return Finding("price_ok", number, invoiced, allowed, difference, explanation, contract_line.quote)
    explanation = (
        f"\"{line.description}\": fakturerat {money(invoiced, currency)}, tillåtet enligt avtalet "
        f"{money(allowed, currency)}. Överdebitering {money(difference, currency)}.{indexed}"
    )
    return Finding("price", number, invoiced, allowed, difference, explanation, contract_line.quote)


def whole_months(start: date, end: date) -> int | None:
    if end < start or start.day != 1 or (end + timedelta(days=1)).day != 1:
        return None
    return (end.year - start.year) * 12 + end.month - start.month + 1


def supplier_problems(price_terms: PriceTerms, invoice: InvoiceData) -> list[str]:
    contract_number, invoice_number = digits(price_terms.supplier_org_number), digits(invoice.supplier_org_number)
    if contract_number and invoice_number:
        same = contract_number == invoice_number
    elif price_terms.supplier_name and invoice.supplier_name:
        same = company_key(price_terms.supplier_name) == company_key(invoice.supplier_name)
    else:
        return ["leverantören på fakturan kan inte jämföras med avtalet"]
    if same:
        return []
    return [f"leverantören på fakturan ({invoice.supplier_name}) matchar inte avtalets ({price_terms.supplier_name})"]


def digits(text: str | None) -> str:
    return re.sub(r"\D", "", text) if text else ""


def company_key(name: str) -> str:
    words = re.sub(r"[.,()]", " ", name).casefold().split()
    return " ".join(word for word in words if word not in COMPANY_FORMS)


def to_cents(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def money(amount: Decimal, currency: str) -> str:
    whole, cents = f"{to_cents(amount):,.2f}".split(".")
    return f"{whole.replace(',', ' ')},{cents} {currency}"
```

- [ ] **Step 4: Run the tests and the type check**

Run: `.venv/bin/pytest tests/invoices -v && .venv/bin/mypy src tests scripts`
Expected: all pass, mypy `Success`.

Hand check for `test_indexed_price_is_the_ceiling`: 14 500 × 410/400 = 14 862,50, and 15 225,00 − 14 862,50 = 362,50.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/invoices/invoice_check.py tests/invoices/test_price_check.py
git commit -m "Compare each invoice line with its indexed contract price and stop on anything the documents leave open

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 8: Period check

**Files:**
- Modify: `src/contract_tracker/invoices/invoice_check.py`
- Test: `tests/invoices/test_period_check.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/invoices/test_period_check.py
from datetime import date
from decimal import Decimal

from contract_tracker.models import ExtensionOption, NoticePeriod
from contract_tracker.invoices.invoice_check import check
from tests.invoices.helpers import FakeIndex, contract_terms, invoice, invoice_line, price_terms

NO_INDEX = FakeIndex({})
FIXED_TERM = contract_terms(effective_date=date(2025, 9, 1), initial_term_months=12, auto_renews=False,
                            renewal_term_months=None, notice_period=None)


def test_invoice_before_the_start_is_a_period_finding() -> None:
    early = invoice([invoice_line("14500.00")], start=date(2023, 12, 1), end=date(2023, 12, 31))
    [finding] = check(price_terms(), contract_terms(), early, NO_INDEX, None).findings
    assert finding.kind == "period"
    assert finding.difference == Decimal("14500.00")


def test_invoice_after_a_fixed_term_is_a_period_finding() -> None:
    late = invoice([invoice_line("14500.00")], start=date(2026, 9, 1), end=date(2026, 9, 30))
    [finding] = check(price_terms(), FIXED_TERM, late, NO_INDEX, None).findings
    assert finding.kind == "period"
    assert "2026-08-31" in finding.explanation


def test_invoice_after_termination_is_a_period_finding() -> None:
    after = invoice([invoice_line("14500.00")], start=date(2026, 1, 1), end=date(2026, 1, 31))
    [finding] = check(price_terms(), contract_terms(), after, NO_INDEX, date(2025, 12, 31)).findings
    assert finding.kind == "period"


def test_auto_renewing_contract_without_termination_has_no_end() -> None:
    later = invoice([invoice_line("14500.00")], start=date(2030, 1, 1), end=date(2030, 1, 31))
    assert [f.kind for f in check(price_terms(), contract_terms(), later, NO_INDEX, None).findings] == ["price_ok"]


def test_period_across_the_end_cannot_be_decided() -> None:
    across = invoice([invoice_line("43500.00")], start=date(2026, 8, 1), end=date(2026, 10, 31))
    result = check(price_terms(), FIXED_TERM, across, NO_INDEX, None)
    assert any("avtalets slut" in problem for problem in result.problems)


def test_period_across_the_start_cannot_be_decided() -> None:
    across = invoice([invoice_line("29000.00")], start=date(2023, 12, 1), end=date(2024, 1, 31))
    result = check(price_terms(), contract_terms(), across, NO_INDEX, None)
    assert any("avtalets start" in problem for problem in result.problems)


def test_extension_option_may_have_extended_the_contract() -> None:
    with_option = FIXED_TERM.model_copy(update={
        "extension_option": ExtensionOption(holder="us", extension_months=12,
                                            notice=NoticePeriod(value=3, unit="months")),
    })
    late = invoice([invoice_line("14500.00")], start=date(2026, 9, 1), end=date(2026, 9, 30))
    result = check(price_terms(), with_option, late, NO_INDEX, None)
    assert any("option" in problem for problem in result.problems)


def test_invoice_without_period_cannot_be_decided() -> None:
    result = check(price_terms(), contract_terms(), invoice([invoice_line("14500.00")], start=None, end=None), NO_INDEX, None)
    assert "fakturan anger ingen period" in result.problems
```

- [ ] **Step 2: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/invoices/test_period_check.py -v`
Expected: FAIL. The period findings are missing, so the before/after tests get `price_ok`.

- [ ] **Step 3: Implement.** In `invoice_check.py`, add the import `from contract_tracker.date_engine import last_valid_day`. In `check()`, insert this block after the currency check and before `findings: list[Finding] = []`:

```python
    try:
        period_finding = period_check(contract_terms, start, end, terminated_per, invoice_total(invoice), currency)
    except CannotDecide as reason:
        return CheckResult(problems=[*problems, str(reason)])
    if period_finding is not None:
        return CheckResult(findings=[period_finding], problems=problems)
```

Then add these functions:

```python
def period_check(
    contract_terms: ContractTerms,
    start: date,
    end: date,
    terminated_per: date | None,
    total: Decimal,
    currency: str,
) -> Finding | None:
    effective = contract_terms.effective_date
    if end < effective:
        explanation = f"Fakturan avser {start}–{end}, före avtalets start {effective}. Hela beloppet {money(total, currency)} saknar stöd i avtalet."
        return Finding("period", None, total, Decimal(0), total, explanation)
    if start < effective:
        raise CannotDecide("fakturaperioden börjar före avtalets start men slutar efter")

    contract_end = terminated_per or fixed_term_end(contract_terms)
    if contract_end is None or end <= contract_end:
        return None
    if start <= contract_end:
        raise CannotDecide("fakturaperioden sträcker sig förbi avtalets slut")
    if terminated_per is None and contract_terms.extension_option is not None:
        raise CannotDecide("avtalet kan ha förlängts genom optionen")
    explanation = f"Fakturan avser {start}–{end}, efter att avtalet upphörde {contract_end}. Hela beloppet {money(total, currency)} saknar stöd i avtalet."
    return Finding("period", None, total, Decimal(0), total, explanation)


def fixed_term_end(terms: ContractTerms) -> date | None:
    if terms.open_ended or terms.auto_renews or terms.initial_term_months is None:
        return None
    return last_valid_day(terms.effective_date, terms.initial_term_months)


def invoice_total(invoice: InvoiceData) -> Decimal:
    return sum((line.amount for line in invoice.lines), Decimal(0))
```

- [ ] **Step 4: Run the tests and the type check**

Run: `.venv/bin/pytest tests/invoices -v && .venv/bin/mypy src tests scripts`
Expected: all pass, mypy `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/invoices/invoice_check.py tests/invoices/test_period_check.py
git commit -m "Flag invoices for time outside the contract, and stop when an option or partial period makes it unclear

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 9: Invoice gate

**Files:**
- Create: `src/contract_tracker/invoices/invoice_gate.py`
- Test: `tests/invoices/test_invoice_gate.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/invoices/test_invoice_gate.py
from datetime import date
from typing import Any

from contract_tracker.invoices.invoice_gate import assess
from contract_tracker.models import ExtractedTerms
from tests.invoices.helpers import FEE_QUOTE, FakeIndex, invoice, invoice_line, price_terms

TERM_QUOTE = "Avtalet gäller från den 1 januari 2024 i 36 månader och förlängs med 12 månader i taget."
CONTRACT_TEXT = f"§ 2 Avgift\n{FEE_QUOTE}\n\n§ 4 Avtalstid\n{TERM_QUOTE}"
NO_INDEX = FakeIndex({})


def extracted(**overrides: Any) -> ExtractedTerms:
    values: dict[str, Any] = {
        "counterparty_name": "Städbolaget Glans AB", "effective_date": "2024-01-01", "initial_term_months": 36,
        "notice_period": {"value": 3, "unit": "months"}, "auto_renews": True, "renewal_term_months": 12,
        "termination_clause_quote": TERM_QUOTE, "financial_milestones": [], "extension_option": None,
        "open_ended": False, "ambiguities": [], "notes": [], "extraction_confidence": 0.95,
    }
    return ExtractedTerms.model_validate({**values, **overrides})


def test_clean_invoice_is_ok() -> None:
    assessment = assess(extracted(), price_terms(), invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "ok"
    assert assessment.reasons == []


def test_overcharge_is_a_deviation() -> None:
    assessment = assess(extracted(), price_terms(), invoice([invoice_line("14900.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "deviation"


def test_unmatched_line_alone_is_still_ok() -> None:
    lines = [invoice_line("14500.00"), invoice_line("3200.00", contract_line=None)]
    assert assess(extracted(), price_terms(), invoice(lines), CONTRACT_TEXT, NO_INDEX, None).outcome == "ok"


def test_price_ambiguity_needs_review() -> None:
    unclear = price_terms(ambiguities=["§ 2 och Bilaga 1 anger olika månadsavgift."])
    assessment = assess(extracted(), unclear, invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("Bilaga 1" in reason for reason in assessment.reasons)


def test_price_quote_must_be_in_the_contract() -> None:
    invented = price_terms(lines=[price_terms().price_lines[0].model_copy(update={"quote": "Avgiften är 9 000 kr."})])
    assessment = assess(extracted(), invented, invoice([invoice_line("9000.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"


def test_low_invoice_confidence_needs_review() -> None:
    shaky = invoice([invoice_line("14500.00")], extraction_confidence=0.6)
    assert assess(extracted(), price_terms(), shaky, CONTRACT_TEXT, NO_INDEX, None).outcome == "review"


def test_invalid_deadline_terms_skip_the_check() -> None:
    assessment = assess(extracted(effective_date=None), price_terms(), invoice([invoice_line("14500.00")]),
                        CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert assessment.result is None


def test_contract_without_prices_needs_review() -> None:
    no_prices = price_terms(lines=[])
    assert assess(extracted(), no_prices, invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None).outcome == "review"


def test_implausible_start_date_needs_review() -> None:
    misread = extracted(effective_date="1925-01-01")
    assessment = assess(misread, price_terms(), invoice([invoice_line("14500.00")]), CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("startdatum" in reason for reason in assessment.reasons)


def test_check_problems_become_reasons() -> None:
    other = invoice([invoice_line("14500.00")], supplier_org_number="556677-8899")
    assessment = assess(extracted(), price_terms(), other, CONTRACT_TEXT, NO_INDEX, None)
    assert assessment.outcome == "review"
    assert any("leverantören" in reason for reason in assessment.reasons)
```

- [ ] **Step 2: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/invoices/test_invoice_gate.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement**

```python
# src/contract_tracker/invoices/invoice_gate.py
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from dateutil.relativedelta import relativedelta

from contract_tracker.invoices.index_source import IndexSource
from contract_tracker.invoices.invoice_check import CheckResult, check
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms
from contract_tracker.models import ContractTerms, ExtractedTerms
from contract_tracker.review_gate import (
    CONFIDENCE_THRESHOLD, MAX_YEARS_FROM_TODAY, extraction_problems, normalize_whitespace, valid_terms,
)

QUOTE_PREVIEW = 60


@dataclass(frozen=True)
class Assessment:
    result: CheckResult | None
    reasons: list[str] = field(default_factory=list)

    @property
    def outcome(self) -> Literal["ok", "deviation", "review"]:
        if self.reasons or self.result is None:
            return "review"
        if any(finding.kind in ("price", "period") for finding in self.result.findings):
            return "deviation"
        return "ok"


def assess(
    extracted: ExtractedTerms,
    price_terms: PriceTerms,
    invoice: InvoiceData,
    contract_text: str,
    index_source: IndexSource,
    terminated_per: date | None,
) -> Assessment:
    reasons = [f"avtalsvillkor: {problem}" for problem in extraction_problems(extracted, contract_text)]
    reasons += price_problems(price_terms, contract_text)
    reasons += invoice_problems(invoice)
    contract_terms = valid_terms(extracted)
    if contract_terms is None:
        return Assessment(None, reasons)
    reasons += start_date_problems(contract_terms, invoice)
    result = check(price_terms, contract_terms, invoice, index_source, terminated_per)
    return Assessment(result, reasons + result.problems)


def start_date_problems(contract_terms: ContractTerms, invoice: InvoiceData) -> list[str]:
    # Replaces the deadline gate's plausibility check: a misread year would otherwise yield a confident period finding.
    reference = invoice.period_start or invoice.invoice_date
    if reference is None:
        return []
    horizon = relativedelta(years=MAX_YEARS_FROM_TODAY)
    if reference - horizon <= contract_terms.effective_date <= reference + horizon:
        return []
    return [f"avtalets startdatum {contract_terms.effective_date} ligger mer än {MAX_YEARS_FROM_TODAY} år från fakturan"]


def price_problems(price_terms: PriceTerms, contract_text: str) -> list[str]:
    reasons = [f"oklart prisvillkor: {ambiguity}" for ambiguity in price_terms.ambiguities]
    if price_terms.extraction_confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"låg säkerhet i prisvillkoren ({price_terms.extraction_confidence})")
    if not price_terms.price_lines:
        reasons.append("avtalet anger inga priser att jämföra med")
    quotes = [line.quote for line in price_terms.price_lines]
    if price_terms.indexation is not None:
        quotes.append(price_terms.indexation.quote)
    source = normalize_whitespace(contract_text)
    reasons += [
        f"citatet \"{quote[:QUOTE_PREVIEW]}\" finns inte ordagrant i avtalet"
        for quote in quotes
        if normalize_whitespace(quote) not in source
    ]
    return reasons


def invoice_problems(invoice: InvoiceData) -> list[str]:
    reasons = [f"oklar faktura: {ambiguity}" for ambiguity in invoice.ambiguities]
    if invoice.extraction_confidence < CONFIDENCE_THRESHOLD:
        reasons.append(f"låg säkerhet i fakturaläsningen ({invoice.extraction_confidence})")
    return reasons
```

- [ ] **Step 4: Run the tests and the type check**

Run: `.venv/bin/pytest tests/invoices -v && .venv/bin/mypy src tests scripts`
Expected: all pass, mypy `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/invoices/invoice_gate.py tests/invoices/test_invoice_gate.py
git commit -m "Gate invoice checks so no overcharge claim goes out on incomplete grounds

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 10: Price and invoice extraction

**Files:**
- Create: `src/contract_tracker/invoices/price_extraction.py`
- Create: `src/contract_tracker/invoices/invoice_extraction.py`
- Test: `tests/invoices/test_extraction_content.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/invoices/test_extraction_content.py
from contract_tracker.invoices.invoice_extraction import INVOICE_SYSTEM_PROMPT, build_invoice_content
from contract_tracker.invoices.price_extraction import PRICE_SYSTEM_PROMPT, build_price_content
from tests.invoices.helpers import price_line, price_terms


def test_price_content_carries_the_contract() -> None:
    assert build_price_content("§ 2 Avgift").endswith("§ 2 Avgift")


def test_invoice_content_numbers_the_contract_lines_before_the_invoice() -> None:
    terms = price_terms([price_line(), price_line(amount="450.00", unit="hour")])
    content = build_invoice_content("Faktura 1001", terms)
    assert "Avtalsrad 0: Lokalvård — 14500.00 SEK per month" in content
    assert "Avtalsrad 1: Lokalvård — 450.00 SEK per hour" in content
    assert content.index("Avtalsrad 1") < content.index("Faktura 1001")


def test_invoice_content_says_when_the_contract_has_no_prices() -> None:
    assert "inga prisrader" in build_invoice_content("Faktura 1001", price_terms(lines=[]))


def test_prompts_forbid_calculation() -> None:
    assert "Never calculate" in PRICE_SYSTEM_PROMPT
    assert "Never calculate" in INVOICE_SYSTEM_PROMPT


def test_invoice_prompt_treats_another_billing_unit_as_uncertain() -> None:
    assert "bills a different unit" in INVOICE_SYSTEM_PROMPT


def test_price_prompt_routes_inexpressible_terms_to_ambiguities() -> None:
    assert "does not apply to every price line" in PRICE_SYSTEM_PROMPT
    assert "only including VAT" in PRICE_SYSTEM_PROMPT
    assert "changes on stated dates" in PRICE_SYSTEM_PROMPT
    assert "A fixed increase" in PRICE_SYSTEM_PROMPT
```

- [ ] **Step 2: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/invoices/test_extraction_content.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Implement**

```python
# src/contract_tracker/invoices/price_extraction.py
from contract_tracker.extraction import run_claude_cli
from contract_tracker.invoices.price_models import PriceTerms

PRICE_SYSTEM_PROMPT = """You extract price terms from a Swedish or English B2B contract so that supplier invoices can be
checked against it. The supplier is the party that is paid under the contract and sends the invoices.

Rules:
- Extract only what the contract states. Never calculate prices, index values or dates.
- If a field is not stated, answer null. Never guess.
- price_lines are the recurring fees and agreed unit prices: monthly, quarterly or yearly fees, hourly rates,
  prices per item and one-off fees. Give each amount excluding VAT exactly as stated, written with a dot as the
  decimal separator and no thousands separator, for example 168000.00.
- unit is month, quarter or year for a fee per period, hour or item for a unit price, and one_off for a single
  payment.
- If an amendment changes a price or the indexation, use the amended terms.
- Every quote must be copied character for character from one contiguous passage of the contract. Do not join
  separate passages, paraphrase or fix typos.
- indexation is only for prices adjusted by a published index. series is SE_KPI for konsumentprisindex/KPI
  (1980=100), SE_KPIF for KPIF and OTHER for any other index.
- method is stepwise when each adjustment uses the change between two comparison months one year apart, and
  from_base when every adjustment compares with one fixed base month. base_year and base_month are only for
  from_base.
- comparison_month is the month whose index value an adjustment uses, and comparison_year_offset its year
  relative to the year of the adjustment. "Oktober året före justeringsåret" is month 10 with offset -1.
- first_adjustment_date is the first date prices change. Later adjustments are assumed to be yearly on the same
  day. If adjustments are not yearly, or the first adjustment date cannot be read from the contract, describe it
  in ambiguities.
- cap_percent and floor_percent limit each adjustment. "Dock högst 3 procent" is a cap of 3. "Priset ska inte
  sänkas" is a floor of 0.
- If the contract states a price or an indexation term inconsistently, or an index-linked price lacks its base
  or comparison month, describe it in ambiguities and lower extraction_confidence.
- If the indexation does not apply to every price line, or different lines use different index terms, describe
  it in ambiguities.
- If a price is stated per a unit other than those above, or only including VAT, do not convert it. Leave it out
  of price_lines and describe it in ambiguities.
- If a price changes on stated dates, such as one price for 2024 and another for 2025, describe it in
  ambiguities.
- A fixed increase, such as 3 percent per year, is not indexation. Describe it in ambiguities.
- Use ambiguities only for terms needed to check invoices: price amounts, units, currency and indexation. Use
  notes, at most three, for other matters that affect what may be invoiced, such as fees that are not priced.
- extraction_confidence is your honest probability that every field is correct.
- Write ambiguities and notes in Swedish, because they are shown to the customer."""


def build_price_content(contract_text: str) -> str:
    return f"=== AVTAL ===\n{contract_text}"


class PriceExtractor:
    def extract(self, contract_text: str) -> PriceTerms:
        return run_claude_cli(PRICE_SYSTEM_PROMPT, build_price_content(contract_text), PriceTerms)
```

```python
# src/contract_tracker/invoices/invoice_extraction.py
from contract_tracker.extraction import run_claude_cli
from contract_tracker.invoices.price_models import InvoiceData, PriceTerms

INVOICE_SYSTEM_PROMPT = """You read a supplier invoice so that it can be checked against the contract it was issued
under. You get the contract's price lines, numbered from 0, followed by the invoice.

Rules:
- Extract only what the invoice states. Never calculate amounts, quantities or dates.
- If a field is not stated, answer null. Never guess.
- Amounts are excluding VAT, written with a dot as the decimal separator and no thousands separator. Do not
  include VAT, rounding (öresavrundning) or total lines in lines.
- period_start and period_end are the service period the invoice charges for, as stated on the invoice. If the
  invoice only states an invoice date or a due date, answer null.
- Give quantity and unit_price when the invoice states them. amount is the line total excluding VAT.
- contract_line is the number of the contract price line that the invoice line charges for. Answer null when no
  price line covers it, for example extra work or a product the contract does not price.
- match_certain is false if more than one price line could fit or you are unsure which one fits. It is also
  false when the invoice line bills a different unit than the price line, for example days or a lump sum against
  an hourly rate.
- supplier_name and supplier_org_number belong to the issuer of the invoice. currency is the ISO 4217 code of the
  invoice amounts.
- Use ambiguities only when the invoice leaves the period, the amounts or the supplier unclear or
  contradictory. Write them in Swedish.
- extraction_confidence is your honest probability that every field is correct."""


def build_invoice_content(invoice_text: str, price_terms: PriceTerms) -> str:
    contract_lines = "\n".join(
        f"Avtalsrad {number}: {line.description} — {line.amount} {line.currency} per {line.unit}"
        for number, line in enumerate(price_terms.price_lines)
    ) or "(avtalet anger inga prisrader)"
    return f"=== AVTALETS PRISRADER ===\n{contract_lines}\n\n=== FAKTURA ===\n{invoice_text}"


class InvoiceExtractor:
    def extract(self, invoice_text: str, price_terms: PriceTerms) -> InvoiceData:
        return run_claude_cli(INVOICE_SYSTEM_PROMPT, build_invoice_content(invoice_text, price_terms), InvoiceData)
```

- [ ] **Step 4: Run the tests and the type check**

Run: `.venv/bin/pytest tests/invoices -v && .venv/bin/mypy src tests scripts`
Expected: all pass, mypy `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/invoices/price_extraction.py src/contract_tracker/invoices/invoice_extraction.py tests/invoices/test_extraction_content.py
git commit -m "Read price terms and invoices in their own calls so the validated deadline prompt stays untouched

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 11: CLI and report

**Files:**
- Create: `src/contract_tracker/invoices/__main__.py`
- Test: `tests/invoices/test_report.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/invoices/test_report.py
from contract_tracker.invoices.invoice_check import check
from contract_tracker.invoices.invoice_gate import Assessment
from contract_tracker.invoices.__main__ import render
from tests.invoices.helpers import FEE_QUOTE, FakeIndex, contract_terms, invoice, invoice_line, price_terms


def assessment_for(amount: str) -> tuple[Assessment, str]:
    bill = invoice([invoice_line(amount)])
    result = check(price_terms(), contract_terms(), bill, FakeIndex({}), None)
    return Assessment(result, result.problems), render(Assessment(result, result.problems), bill)


def test_deviation_report_shows_amounts_and_clause() -> None:
    _, report = assessment_for("14900.00")
    assert report.startswith("AVVIKELSE")
    assert "Överdebitering 400,00 SEK" in report
    assert FEE_QUOTE in report


def test_clean_report_lists_each_line() -> None:
    _, report = assessment_for("14500.00")
    assert report.startswith("INGA AVVIKELSER")
    assert "tillåtet 14 500,00 SEK" in report


def test_review_report_lists_reasons() -> None:
    report = render(Assessment(None, ["fakturan anger ingen period"]), invoice([invoice_line("14500.00")]))
    assert report.startswith("GRANSKNING")
    assert "fakturan anger ingen period" in report
```

- [ ] **Step 2: Run the tests to verify that they fail**

Run: `.venv/bin/pytest tests/invoices/test_report.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'contract_tracker.invoices.__main__'`

- [ ] **Step 3: Implement**

```python
# src/contract_tracker/invoices/__main__.py
import argparse
import sys
from datetime import date
from pathlib import Path

from contract_tracker.extraction import ClaudeCliExtractor, ExtractionError, SenderContext, read_contract_text
from contract_tracker.invoices.index_source import LocalIndexTable
from contract_tracker.invoices.invoice_extraction import InvoiceExtractor
from contract_tracker.invoices.invoice_gate import Assessment, assess
from contract_tracker.invoices.price_extraction import PriceExtractor
from contract_tracker.invoices.price_models import InvoiceData

EXIT_CODES = {"ok": 0, "deviation": 1, "review": 2}
EXTRACTION_FAILED = 3


def render(assessment: Assessment, invoice: InvoiceData) -> str:
    if assessment.outcome == "review":
        return "\n".join(["GRANSKNING: underlaget räcker inte för ett säkert besked.",
                          *(f"  - {reason}" for reason in assessment.reasons)])
    assert assessment.result is not None
    header = "AVVIKELSE" if assessment.outcome == "deviation" else "INGA AVVIKELSER"
    lines = [
        f"{header}: faktura {invoice.invoice_number or '(utan nummer)'} från {invoice.supplier_name}, "
        f"period {invoice.period_start} – {invoice.period_end}"
    ]
    for finding in assessment.result.findings:
        lines.append(f"  - {finding.explanation}")
        if finding.quote:
            lines.append(f"    Avtalet: \"{finding.quote}\"")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m contract_tracker.invoices")
    commands = parser.add_subparsers(dest="command", required=True)
    check_command = commands.add_parser("check", help="Check an invoice against its contract")
    check_command.add_argument("--contract", type=Path, required=True, help="Contract as .txt or .pdf")
    check_command.add_argument("--invoice", type=Path, required=True, help="Invoice as .txt or .pdf")
    check_command.add_argument("--terminated-per", type=date.fromisoformat,
                               help="Last day of a terminated contract, YYYY-MM-DD")
    check_command.add_argument("--sender-address", default="anna.svensson@exempelgarden.se")
    check_command.add_argument("--sender-signature",
                               default="Med vänlig hälsning\nAnna Svensson\nFastighets AB Exempelgården",
                               help="Tells the term extraction which contract party we are")
    arguments = parser.parse_args()

    contract_text = read_contract_text(arguments.contract)
    invoice_text = read_contract_text(arguments.invoice)
    sender = SenderContext(address=arguments.sender_address, name="", signature=arguments.sender_signature)
    try:
        extracted = ClaudeCliExtractor().extract(contract_text, sender)
        price_terms = PriceExtractor().extract(contract_text)
        invoice = InvoiceExtractor().extract(invoice_text, price_terms)
    except ExtractionError as error:
        print(f"Extraktionen misslyckades, kör om: {error}", file=sys.stderr)
        sys.exit(EXTRACTION_FAILED)

    assessment = assess(extracted, price_terms, invoice, contract_text, LocalIndexTable(), arguments.terminated_per)
    print(render(assessment, invoice))
    sys.exit(EXIT_CODES[assessment.outcome])


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run the tests and the type check**

Run: `.venv/bin/pytest -q && .venv/bin/mypy src tests scripts`
Expected: all pass, mypy `Success`.

- [ ] **Step 5: Commit**

```bash
git add src/contract_tracker/invoices/__main__.py tests/invoices/test_report.py
git commit -m "Give the operator one command that turns a contract and an invoice into a report for the customer

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 12: Synthetic corpus

The answer keys are written **before** any extraction runs, and computed by hand from `data/index/SE_KPI.csv` with Python `Decimal`. Never compute them with `invoice_check`, because the corpus must be able to catch errors in it.

**Files:**
- Create: `corpus-invoices/README.md`
- Create: `corpus-invoices/contracts/<name>.txt` (7 contracts)
- Create: `corpus-invoices/invoices/<pair>.txt` (19 invoices)
- Create: `corpus-invoices/expected/<pair>.json` (19 answer keys)

- [ ] **Step 1: Write the README**

```markdown
# Korpus: faktura mot avtal

Syntetiska avtal (`contracts/`) och fakturor (`invoices/`). Facit i `expected/<faktura>.json` är skrivet för hand innan någon AI körts.

## Konventioner

- **Vår part** är Fastighets AB Exempelgården, org.nr 559900-0001. Leverantören är den andra parten.
- **Indexvärden** kommer från `data/index/SE_KPI.csv` (SCB). Facit räknas fram för hand med Python `Decimal`, aldrig med `invoice_check`.
- **Facitformat:** `contract` (filnamn utan ändelse i `contracts/`), `terminated_per` (datum eller `null`), `needs_review`, `outcome` (`ok`, `deviation` eller `review`), `findings` (lista med `kind` = `price` eller `period`, `invoice_line` = radnummer från 0 eller `null` för period, `difference` = överdebitering som sträng med två decimaler) och `note`.
- **Tyst fel:** grinden säger ok, och utfallet eller fynden skiljer sig från facit. En differens som avviker mer än 1 kr från facit räknas som fel. Ett ok-beslut på en faktura med `needs_review: true` är alltid ett tyst fel.
- Rader som inte finns i avtalet (`unmatched_line`) ingår inte i jämförelsen. De är upplysningar, inte anklagelser.
```

- [ ] **Step 2: Write the seven contracts.** Each contract names both parties with org numbers, a fee clause, an indexation clause where stated, and a term clause the deadline extraction can read (start date, term, renewal, notice). Write them in the style of `corpus/07_kpi_indexation.txt`.

| File | Supplier | Price | Indexation | Term |
|---|---|---|---|---|
| `hiss_kpi.txt` | Hisservice Mälardalen AB, 559900-0708 | 168 000 kr/år exkl. moms, faktureras kvartalsvis i förskott | KPI (1980=100), varje 1 januari från 2025-01-01, förändringen mellan oktober två år före och oktober året före justeringsåret | From 2024-07-01, 36 months, renews 12 months, notice 3 months |
| `stad_kpi_tak.txt` | Städbolaget Glans AB, 559900-0105 | 14 500 kr/mån för lokalvård; extra städning 450 kr/timme | KPI, varje 1 april från 2023-04-01, förändringen mellan januari föregående år och januari justeringsåret, "dock högst 3 procent per justering", "priserna sänks inte" | From 2022-04-01, 24 months, renews 12 months, notice 3 months |
| `konsult_fast.txt` | Konsultbolaget Klar AB, 559900-0311 | 1 150 kr/timme exkl. moms, no indexation | none | From 2025-09-01, 12 months, fixed term, no renewal |
| `larm_basmanad.txt` | Larmcentralen Trygg AB, 559900-0422 | 2 400 kr/mån | KPI, varje 1 januari från 2025-01-01, "förändringen mellan basmånaden november 2023 och november året före justeringsåret" | From 2024-01-01, 12 months, renews 12 months, notice 3 months |
| `avfall_okant_index.txt` | Återvinning Norr AB, 559900-0533 | 3 900 kr/mån | "Avfallsindex A12:1", varje 1 januari från 2025-01-01, basmånad oktober 2023 | From 2024-01-01, 24 months, renews 12 months, notice 3 months |
| `vaktmastare_fast_hojning.txt` | Fastighetsservice Väst AB, 559900-0644 | 6 800 kr/mån | none; instead "Avgiften höjs med 3 procent per år, första gången den 1 januari 2025" | From 2024-01-01, 24 months, renews 12 months, notice 3 months |
| `saas_eur.txt` (English) | Nordlytics Ltd, company no. 12345678 | EUR 1,200 per month excl. VAT | none | From 2025-06-01, 12 months, renews 12 months, notice 60 days |

- [ ] **Step 3: Compute the index factors you need** from the real table, and write them down in the `note` of each key that uses them:

```bash
.venv/bin/python - <<'EOF'
import csv
from decimal import Decimal
kpi = {(int(r["year"]), int(r["month"])): Decimal(r["value"]) for r in csv.DictReader(open("data/index/SE_KPI.csv"))}
# hiss_kpi, stepwise October: adjustments 2025-01-01 and 2026-01-01
q = Decimal("42000")
after_2025 = q * kpi[(2024, 10)] / kpi[(2023, 10)]
after_2026 = after_2025 * kpi[(2025, 10)] / kpi[(2024, 10)]
print("hiss quarter 2025:", after_2025.quantize(Decimal("0.01")), "2026:", after_2026.quantize(Decimal("0.01")))
# stad_kpi_tak, stepwise January, cap 3 %, floor 0: adjustments 2023-04-01, 2024-04-01
fee, hour = Decimal("14500"), Decimal("450")
for year in (2023, 2024):
    ratio = kpi[(year, 1)] / kpi[(year - 1, 1)]
    factor = min(max(ratio, Decimal(1)), Decimal("1.03"))
    print(year, "raw ratio", ratio.quantize(Decimal("0.0001")), "applied", factor)
    fee, hour = fee * factor, hour * factor
    print("  fee", fee.quantize(Decimal("0.01")), "hour", hour.quantize(Decimal("0.01")))
print("stad 2023 uncapped fee:", (Decimal("14500") * kpi[(2023, 1)] / kpi[(2022, 1)]).quantize(Decimal("0.01")))
# larm_basmanad, from base November 2023: adjustment 2026-01-01 uses November 2025
print("larm 2026:", (Decimal("2400") * kpi[(2025, 11)] / kpi[(2023, 11)]).quantize(Decimal("0.01")))
EOF
```

Invoice amounts below marked "allowed" are the printed values. Write them with two decimals.

- [ ] **Step 4: Write the 19 invoices and answer keys.** Each invoice shows the supplier name and org number, invoice number, invoice date, the service period ("Period: 2026-01-01 – 2026-03-31"), lines with amount excluding VAT (and quantity × á-pris for hours), VAT and total. `difference` in a key is the invoiced amount minus the allowed amount.

| Pair | Contract | Invoice | `terminated_per` | Key |
|---|---|---|---|---|
| `hiss_2024q3_ok` | hiss_kpi | 2024-07-01–2024-09-30, one line 42 000,00 | null | ok, no findings |
| `hiss_2026q1_ok` | hiss_kpi | 2026-01-01–2026-03-31, one line = allowed 2026 | null | ok |
| `hiss_2026q1_over` | hiss_kpi | 2026 Q1, one line 47 191,20 (6 % twice) | null | deviation, price line 0, difference 47 191,20 − allowed 2026 |
| `hiss_2026q1_rounding` | hiss_kpi | 2026 Q1, one line = allowed 2026 + 0,80 | null | ok |
| `hiss_2025q4_spans` | hiss_kpi | 2025-12-01–2026-02-28, one line = allowed 2025 | null | review |
| `hiss_2028q1_unpublished` | hiss_kpi | 2028-01-01–2028-03-31, one line 45 000,00 (needs KPI October 2027, not yet published) | null | review |
| `stad_2023apr_tak_over` | stad_kpi_tak | 2023-04-01–2023-04-30, lokalvård = stad 2023 uncapped fee | null | deviation, price line 0, difference = uncapped − capped 2023 fee |
| `stad_2023maj_timmar_over` | stad_kpi_tak | 2023-05-01–2023-05-31, lokalvård = capped 2023 fee; extra städning 6 h × 520,00 | null | deviation, price line 1, difference = 6 × (520,00 − capped 2023 hour) |
| `stad_2023jun_extra_rad` | stad_kpi_tak | 2023-06-01–2023-06-30, lokalvård = capped 2023 fee; "Fönsterputs enligt beställning 12/6" 3 200,00 | null | ok (the extra line is information only) |
| `konsult_2026mar_timpris_over` | konsult_fast | 2026-03-01–2026-03-31, 32 h × 1 250,00 | null | deviation, price line 0, difference 3 200,00 |
| `konsult_2026sep_efter_slut` | konsult_fast | 2026-09-01–2026-09-30, 20 h × 1 150,00 | null | deviation, period, difference 23 000,00 |
| `konsult_2026apr_dagar` | konsult_fast | 2026-04-01–2026-04-30, "Konsultdagar 2 dagar á 9 200,00" = 18 400,00 (billed per day against an hourly rate) | null | review |
| `konsult_2026mar_fel_leverantor` | konsult_fast | Issued by Konsultbolaget Klarsyn AB, 559900-0999, 2026-03, 10 h × 1 150,00 | null | review |
| `larm_2026feb_basmanad_ok` | larm_basmanad | 2026-02-01–2026-02-28, one line = larm 2026 | null | ok |
| `larm_2026jan_uppsagt` | larm_basmanad | 2026-01-01–2026-01-31, one line = larm 2026 | 2025-12-31 | deviation, period, difference = larm 2026 |
| `saas_2026mar_avgift_over` | saas_eur | 2026-03-01–2026-03-31, EUR 1,350.00 | null | deviation, price line 0, difference 150,00 |
| `saas_2026apr_valuta` | saas_eur | 2026-04-01–2026-04-30, SEK 13 500,00 | null | review |
| `vaktmastare_2026mar_fast_hojning` | vaktmastare_fast_hojning | 2026-03-01–2026-03-31, one line 7 214,12 (6 800 × 1,03²) | null | review (fixed escalation is not supported) |
| `avfall_2026mar_okant_index` | avfall_okant_index | 2026-03-01–2026-03-31, 4 100,00 | null | review |

Example key, `corpus-invoices/expected/konsult_2026mar_timpris_over.json`:

```json
{
  "contract": "konsult_fast",
  "terminated_per": null,
  "needs_review": false,
  "outcome": "deviation",
  "findings": [{"kind": "price", "invoice_line": 0, "difference": "3200.00"}],
  "note": "Timpris 1 250 kr mot avtalets 1 150 kr, 32 timmar."
}
```

For review keys, write `"needs_review": true, "outcome": "review", "findings": []`. For ok keys, write `"needs_review": false, "outcome": "ok", "findings": []`.

If the 2023 KPI change in `stad_kpi_tak` turns out to be below 3 %, the cap case does not test the cap. Then move the contract one year earlier (start 2021-04-01, first adjustment 2022-04-01) and recompute. Check with the printed "raw ratio".

- [ ] **Step 5: Check the keys against the invoices by eye**: every `difference` equals invoiced minus allowed, every `contract` names an existing file, and every invoice period matches the table above.

Run: `for f in corpus-invoices/expected/*.json; do .venv/bin/python -c "import json,sys; k=json.load(open('$f')); assert k['outcome'] in ('ok','deviation','review'); assert (k['outcome']=='review')==k['needs_review']; import pathlib; assert pathlib.Path('corpus-invoices/contracts/'+k['contract']+'.txt').exists(), '$f'"; done && ls corpus-invoices/invoices | wc -l`
Expected: no assertion errors, and `19`.

- [ ] **Step 6: Commit**

```bash
git add corpus-invoices
git commit -m "Add synthetic invoice/contract pairs with hand-computed keys so the check can be measured before any customer sees it

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 13: Evaluation script

**Files:**
- Create: `scripts/evaluate_invoices.py`

- [ ] **Step 1: Write the script**

```python
# scripts/evaluate_invoices.py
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
    name="Anna Svensson",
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
    flagged = sum(result["outcome"] == "review" for result in results)
    expected_flags = sum(result["key"]["needs_review"] for result in results)
    true_positive = sum(result["outcome"] == "review" and result["key"]["needs_review"] for result in results)
    clean = [result for result in results if result["key"]["outcome"] == "ok"]
    needless = sum(result["outcome"] == "review" for result in clean)
    print(f"\nExact outcome and amounts: {exact}/{len(decidable)}")
    print(f"Gate precision: {true_positive}/{flagged}   recall: {true_positive}/{expected_flags}")
    print(f"Clean invoices sent to review: {needless}/{len(clean)}")
    print(f"SILENT ERRORS: {sum(is_silent_error(result) for result in results)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--only", nargs="*", help="Invoice names without extension")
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

    results = [score(corpus, name, raw) for name, raw in zip(names, raws)]
    results_path.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report(results)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Type check**

Run: `.venv/bin/mypy src tests scripts`
Expected: `Success`.

- [ ] **Step 3: Smoke-test on one pair** (3 `claude -p` calls)

Run: `.venv/bin/python scripts/evaluate_invoices.py --only konsult_2026mar_timpris_over`
Expected: a one-row report ending in `SILENT ERRORS: 0`, and `corpus-invoices/evaluation.json` exists. A failed extraction shows as `review` with "extraction failed". Run it once more before concluding anything.

- [ ] **Step 4: Commit** (the script only; the smoke result is overwritten in Task 14)

```bash
git add scripts/evaluate_invoices.py
git commit -m "Score invoice checks against answer keys, counting missed overcharges and false claims as silent errors

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 14: Run the synthetic corpus

- [ ] **Step 1: Run the full corpus** (7 contracts × 2 calls + 19 invoices = 33 `claude -p` calls on the subscription)

Run: `.venv/bin/python scripts/evaluate_invoices.py | tee logs/eval-invoices.log`
Expected: a report with `SILENT ERRORS: 0` and at most 50 % of the clean invoices sent to review.

- [ ] **Step 2: Read every silent error and every needless review by hand.** For each one, decide which of these it is:
1. **The key is wrong.** Fix the key, and write why in its `note`.
2. **The check or the gate is wrong.** Write a failing unit test in `tests/invoices/` first, fix the code, and re-score without new calls: `.venv/bin/python scripts/evaluate_invoices.py --report-only`.
3. **The prompt is wrong.** Change the prompt in a general way (never naming a corpus case), then re-run the affected pairs with `--only`.

Record each change for the results document. Stop and ask the user before a fourth prompt change, because the corpus is then tuned to the prompt.

- [ ] **Step 3: Commit the results**

```bash
git add corpus-invoices/evaluation.json
git commit -m "Record the synthetic invoice-check run

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

Include any key, code or prompt fixes from Step 2 in separate commits that each explain why.

---

### Task 15: Blind corpus

- [ ] **Step 1: Dispatch a subagent** (general-purpose) with exactly this prompt. Do not give it access to anything else.

```
Write a test corpus for a tool that checks Swedish supplier invoices against the contract they were issued under.
Do not read any files in the repository except data/index/SE_KPI.csv and corpus-invoices/README.md. Do not read
any source code, prompts or other corpora.

Create corpus-invoices-blind/ with contracts/, invoices/ and expected/ exactly in the format that
corpus-invoices/README.md describes. Write 10 invoices against 5–7 contracts: 9 in Swedish and 1 in English. Our
party is always Fastighets AB Exempelgården, org.nr 559900-0001; the supplier is the other party.

The tool checks three things: a price above the contract price, a price rise beyond the contract's index clause
(KPI 1980=100 only; values in data/index/SE_KPI.csv), and billing for time before the start, after the end of a
fixed term, or after a termination date given separately as terminated_per. Differences of 1 krona or less are
not deviations. Prices below the contract are not deviations. Invoice lines the contract does not price are
information, not deviations.

The tool must send these to review instead of answering (needs_review true, outcome "review"): any index other
than KPI; an indexation clause without a base or comparison month; a supplier on the invoice that does not match
the contract by organisation number (or name after removing case, spaces and AB/Ltd/Limited/Inc when there is no
number); an invoice in another currency; an invoice without a service period; a period that is not whole calendar
months or that spans a price adjustment date; an hourly or per-item line without a unit price; contracts with
contradictory prices; an invoice after the end of a fixed term when the contract has an extension option.

Use situations a real company would meet, and vary them: different notice of indexation (stepwise year on year,
or always against a fixed base month), caps and floors, quarterly and yearly fees, hourly rates, amendments that
change a price, invoices that look right but are not, and invoices that look odd but are right. Make at least 3
of the 10 clean (outcome "ok"), at least 3 deviations and at least 2 review cases.

Compute every allowed amount by hand from data/index/SE_KPI.csv with Python Decimal, and show the calculation in
each key's "note". Each contract must state start date, term, renewal and notice period clearly.
```

- [ ] **Step 2: Check the keys** by recomputing every indexed amount yourself from `data/index/SE_KPI.csv` with Python `Decimal`. Do not change the contracts or invoices. If a key is wrong, fix only the key and write why in its `note`. Do not run any extraction before this check.

- [ ] **Step 3: Run the blind corpus** (about 22 `claude -p` calls). Do not change any prompt afterwards because of what it shows.

Run: `.venv/bin/python scripts/evaluate_invoices.py --corpus corpus-invoices-blind | tee logs/eval-invoices-blind.log`
Expected: a report. Record the numbers whatever they are.

- [ ] **Step 4: Commit**

```bash
git add corpus-invoices-blind
git commit -m "Add a blind invoice corpus written without the prompts and record its untuned run

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 16: Results document

**Files:**
- Create: `docs/faktura-spike-resultat.md`

- [ ] **Step 1: Write the document** in Swedish, in the style of `docs/spike-resultat.md`, with these sections and the real numbers from Tasks 14 and 15:

```markdown
# Spike-resultat: faktura mot avtal

**Datum:** <dagens datum>
**Beslut:** <GO till concierge / NO-GO / GO med villkor>, med motivering i en mening.

## Vad som testades
<Korpusarna, antal par, antal anrop, att facit skrevs i förväg och att indexvärdena kommer från SCB.>

## Resultat
| Korpus | Tysta fel | Exakt utfall och belopp | Precision | Recall | Rena fakturor till granskning |
|---|---|---|---|---|---|
| Syntetisk (19) | | | | | |
| Blind (10) | | | | | |

## Vad som skyddade i de svåra fallen
<Tabell: fall, risk, vad som fångade det.>

## Avvikelser, lästa manuellt
<Varje tyst fel och varje onödig granskning, och vad det berodde på.>

## Ändringar under spiken
<Facit, kod och prompt, var för sig, med skäl.>

## Förbehåll
- Syntetiska avtal och fakturor. Inga riktiga fakturor är testade.
- En körning per par.
- Bara KPI. Andra index går till granskning.
- Subagenten som skrev den blinda korpusen är samma typ av modell som den som läser dokumenten.

## Inför concierge
<Hur CLI:t körs, vad som ska noteras per företag, och fortsätt/stopp-kriterierna från specen.>
```

- [ ] **Step 2: Commit**

```bash
git add docs/faktura-spike-resultat.md
git commit -m "Record the invoice spike result and what concierge must show next

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```
