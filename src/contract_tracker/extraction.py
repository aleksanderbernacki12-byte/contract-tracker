import json
import subprocess
from pathlib import Path

from pypdf import PdfReader

from contract_tracker.models import ExtractedTerms

MODEL = "opus"

SYSTEM_PROMPT = """You extract contract terms from a Swedish or English B2B contract for a termination-deadline tracker.
Our company is {our_party}. counterparty_name is the legal name of the other party.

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
- extraction_confidence is your honest probability that every field is correct."""


def read_contract_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        return "\n".join(page.extract_text() for page in PdfReader(path).pages)
    return path.read_text(encoding="utf-8")


def extract_terms(source_text: str, our_party: str) -> ExtractedTerms:
    # Runs through the Claude Code CLI on the subscription; production must switch to the API with a key.
    completed = subprocess.run(
        [
            "claude", "-p",
            "--model", MODEL,
            "--system-prompt", SYSTEM_PROMPT.format(our_party=our_party),
            "--json-schema", json.dumps(ExtractedTerms.model_json_schema()),
            "--tools", "",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--setting-sources", "",
            "--no-session-persistence",
            "--output-format", "json",
        ],
        input=source_text,
        capture_output=True,
        text=True,
        check=True,
    )
    return parse_claude_output(completed.stdout)


def parse_claude_output(stdout: str) -> ExtractedTerms:
    result = json.loads(stdout)
    if result.get("is_error"):
        raise RuntimeError(f"claude -p failed: {result.get('result')}")
    return ExtractedTerms.model_validate(result["structured_output"])
