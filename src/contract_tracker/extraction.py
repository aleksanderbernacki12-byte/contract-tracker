import json
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ValidationError
from pypdf import PdfReader

from contract_tracker.models import ExtractedTerms
from contract_tracker.usage_log import record_failure, record_from_cli_result, write_usage

MODEL = "opus"
CLI_TIMEOUT_SECONDS = 600

SYSTEM_PROMPT = """You extract contract terms from a Swedish or English B2B contract for a termination-deadline tracker.
The contract was emailed to us by a person. "Our company" is the contract party that this sender represents. Work it
out from the sender's address, name and email text, which come before the contract, and from the parties named in the
contract. counterparty_name is the legal name of the other party. If you cannot tell which party the sender represents,
describe that in ambiguities.

Rules:
- Extract only what the contract states. Never calculate end dates or deadlines.
- If a field is not stated, answer null. Never guess.
- If the contract states a value inconsistently, for example two clauses or an appendix giving different notice
  periods without a stated order of precedence, answer null for that field, describe the conflict in
  ambiguities and lower extraction_confidence. A clause that an amendment explicitly replaces is not a conflict.
- If an amendment replaces a clause, use the amended wording.
- Convert years to months and weeks to days (one week is 7 days). Keep days as days. These conversions are not
  ambiguities.
- A right for one party to extend a fixed-term contract by notifying the other party is not automatic
  renewal. Set auto_renews to false and describe the right in extension_option. holder is "us" when our
  company has the right.
- A contract that runs until further notice ("tills vidare") and can be terminated on any day with a notice
  period is open_ended, possibly after a minimum term given in initial_term_months. A contract that can only be
  terminated to the end of a fixed period, such as each contract year, is not open_ended: express those periods
  with initial_term_months, auto_renews and renewal_term_months.
- termination_clause_quote must be copied character for character from one contiguous passage of the contract.
  Do not join separate passages, paraphrase or fix typos.
- financial_milestones are dated or recurring financial changes such as indexation, price adjustments or one-off
  payments. The regular recurring fee is not a milestone.
- extraction_confidence is your honest probability that every field is correct. Matters you put in notes do not
  make the fields less certain.
- Use ambiguities only when the contract leaves open or contradictory one of the terms the deadlines are
  calculated from: the start date, the initial term, renewal, the notice period for termination at the end of a
  term, or an extension option. Also use it when you cannot tell which party the sender represents.
- If the term starts on an event and the contract states the date of that event, that date is effective_date.
  If the start date must be calculated from an event date, such as the first day of the month after delivery,
  or the event has no stated date, answer null for effective_date and describe it in ambiguities.
- These are not ambiguities: rights to terminate early on an event such as breach, insolvency, change of
  ownership or a lost permit; blank signature or date lines when the term dates are stated; appendices or general
  terms that are referred to but not attached, unless the term or notice period is stated only there; price, fee
  and indexation terms; unfilled party names when you can still tell which party the sender represents.
- Use notes, at most three, for the most important of those matters, or when the contract states a date but a
  later event could change it. Never use notes to restate terms, parties or the sender.
- Write ambiguities, notes and financial milestone descriptions in English, because they are shown to the customer."""


class ExtractionError(Exception):
    """The model could not be reached or returned no usable terms; the caller may retry."""


@dataclass(frozen=True)
class SenderContext:
    address: str
    name: str
    signature: str


class Extractor(Protocol):
    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms: ...


def read_contract_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        return "\n".join(page.extract_text() for page in PdfReader(path).pages)
    return path.read_text(encoding="utf-8")


def build_user_content(contract_text: str, sender: SenderContext) -> str:
    return (
        f"Sender: {sender.name} <{sender.address}>\n"
        f"Email text:\n{sender.signature}\n\n"
        f"=== CONTRACT ===\n{contract_text}"
    )


class ClaudeCliExtractor:
    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        # Runs through the Claude Code CLI on the subscription; external demos use ApiExtractor instead.
        return run_claude_cli(SYSTEM_PROMPT, build_user_content(contract_text, sender), ExtractedTerms)


def run_claude_cli[SchemaT: BaseModel](system_prompt: str, user_content: str, schema: type[SchemaT]) -> SchemaT:
    started = time.monotonic()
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
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        write_usage(record_failure("cli", schema.__name__, MODEL, f"{type(error).__name__}: {error}", _elapsed_ms(started)))
        raise ExtractionError(str(error)) from error
    try:
        parsed = parse_structured_output(completed.stdout, schema)
    except (RuntimeError, ValidationError, json.JSONDecodeError, KeyError) as error:
        _log_cli_usage(completed.stdout, schema.__name__, started, ok=False, error=f"{type(error).__name__}: {error}")
        raise ExtractionError(str(error)) from error
    _log_cli_usage(completed.stdout, schema.__name__, started, ok=True)
    return parsed


def _elapsed_ms(started: float) -> int:
    return round((time.monotonic() - started) * 1000)


def _log_cli_usage(stdout: str, schema: str, started: float, ok: bool, error: str | None = None) -> None:
    # The CLI's JSON result carries total_cost_usd and token usage; keep them before the result is discarded.
    try:
        result = json.loads(stdout)
    except json.JSONDecodeError:
        result = None
    if isinstance(result, dict):
        write_usage(record_from_cli_result(result, schema, MODEL, ok, error[:300] if error else None))
    else:
        write_usage(record_failure("cli", schema, MODEL, error or "unreadable CLI output", _elapsed_ms(started)))


def parse_claude_output(stdout: str) -> ExtractedTerms:
    return parse_structured_output(stdout, ExtractedTerms)


def parse_structured_output[SchemaT: BaseModel](stdout: str, schema: type[SchemaT]) -> SchemaT:
    result = json.loads(stdout)
    if result.get("is_error"):
        raise RuntimeError(f"claude -p failed: {result.get('result')}")
    return schema.model_validate(result["structured_output"])
