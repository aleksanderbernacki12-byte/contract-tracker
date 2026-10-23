import json
from datetime import date, datetime
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from contract_tracker.date_engine import add_working_days
from contract_tracker.mailbot.bot import Bot
from contract_tracker.mailbot.mail_source import Thread
from contract_tracker.models import ContractTerms


REPLY_WORKING_DAYS = 2


def reply_due(created_at: str) -> date:
    received = datetime.fromisoformat(created_at).astimezone(ZoneInfo("Europe/Stockholm")).date()
    return add_working_days(received, REPLY_WORKING_DAYS)


def parse_overrides(assignments: list[str]) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for assignment in assignments:
        field, _, value = assignment.partition("=")
        try:
            overrides[field] = json.loads(value)
        except json.JSONDecodeError:
            overrides[field] = value
    return overrides


def approve(bot: Bot, contract_id: int, overrides: dict[str, Any]) -> None:
    with bot.exclusive():
        stored = bot.store.contract(contract_id)
        extracted = json.loads(stored.extracted_json)
        if stored.status == "approved" and stored.approved_json is not None and not overrides:
            # Resumes a delivery that was cut off; send_result skips the mails that already went out.
            terms = ContractTerms.model_validate_json(stored.approved_json)
        elif stored.status != "awaiting_review":
            raise ValueError(f"ct-{contract_id} is already {stored.status}; nothing was sent")
        else:
            try:
                terms = ContractTerms.model_validate({**extracted, **overrides})
            except ValidationError as error:
                raise ValueError(f"ct-{contract_id} is still incomplete, add --set for: {error}") from error
            bot.store.approve_contract(contract_id, terms.model_dump_json(), json.dumps(overrides))
        thread = Thread(stored.message_id, stored.sender_address, stored.subject)
        bot.send_result(thread, terms, extracted.get("notes", []), contract_id)
