import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError
from pypdf import PdfReader

from contract_tracker.models import ExtractedTerms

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
- Convert years to months. Keep days as days.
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
- extraction_confidence is your honest probability that every field is correct.
- Use ambiguities when the contract itself leaves a date open or contradictory, including a date tied to an event
  whose date the contract does not give. Use notes, at most three, only when the contract states the date but a
  later event could change it. Never use notes to restate terms, parties or the sender.
- Write ambiguities, notes and financial milestone descriptions in Swedish, because they are shown to the customer."""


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
        f"Avsändare: {sender.name} <{sender.address}>\n"
        f"Mejltext:\n{sender.signature}\n\n"
        f"=== AVTAL ===\n{contract_text}"
    )


class ClaudeCliExtractor:
    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        # Runs through the Claude Code CLI on the subscription; external demos use ApiExtractor instead.
        try:
            completed = subprocess.run(
                [
                    "claude", "-p",
                    "--model", MODEL,
                    "--system-prompt", SYSTEM_PROMPT,
                    "--json-schema", json.dumps(ExtractedTerms.model_json_schema()),
                    "--tools", "",
                    "--strict-mcp-config",
                    "--disable-slash-commands",
                    "--setting-sources", "",
                    "--no-session-persistence",
                    "--output-format", "json",
                ],
                input=build_user_content(contract_text, sender),
                capture_output=True,
                text=True,
                check=True,
                timeout=CLI_TIMEOUT_SECONDS,
            )
            return parse_claude_output(completed.stdout)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, RuntimeError, ValidationError) as error:
            raise ExtractionError(str(error)) from error


def parse_claude_output(stdout: str) -> ExtractedTerms:
    result = json.loads(stdout)
    if result.get("is_error"):
        raise RuntimeError(f"claude -p failed: {result.get('result')}")
    return ExtractedTerms.model_validate(result["structured_output"])
