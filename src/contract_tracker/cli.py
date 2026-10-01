import argparse
import sys
from datetime import date
from pathlib import Path

from contract_tracker.calendar_export import to_ics
from contract_tracker.date_engine import calendar_events
from contract_tracker.extraction import ClaudeCliExtractor, SenderContext, read_contract_text
from contract_tracker.models import ContractTerms
from contract_tracker.review_gate import review


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m contract_tracker")
    parser.add_argument("contract", type=Path, help="Contract as .txt or .pdf")
    parser.add_argument("--sender-address", default="anna.svensson@exempelgarden.se")
    parser.add_argument("--sender-signature", default="Med vänlig hälsning\nAnna Svensson\nFastighets AB Exempelgården")
    parser.add_argument("--contract-id", help="Stable id for calendar UIDs. Defaults to the file name")
    parser.add_argument("--output", type=Path, help="Defaults to <contract name>.ics in the current directory")
    arguments = parser.parse_args()
    contract: Path = arguments.contract

    source_text = read_contract_text(contract)
    sender = SenderContext(address=arguments.sender_address, name="", signature=arguments.sender_signature)
    extracted = ClaudeCliExtractor().extract(source_text, sender)
    print(extracted.model_dump_json(indent=2, exclude={"termination_clause_quote"}))

    decision = review(extracted, source_text, date.today())
    if decision.needs_review:
        print("\nNEEDS REVIEW, no calendar file written:")
        for reason in decision.reasons:
            print(f"  - {reason}")
        sys.exit(2)

    events = calendar_events(ContractTerms.model_validate(extracted.model_dump()), date.today())
    print()
    for event in events:
        print(f"{event.date}  {event.title}")

    output: Path = arguments.output or Path(f"{contract.stem}.ics")
    output.write_bytes(to_ics(events, arguments.contract_id or contract.stem))
    print(f"\nWrote {output}")
