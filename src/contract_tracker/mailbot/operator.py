import json
from typing import Any

from pydantic import ValidationError

from contract_tracker.date_engine import calendar_events
from contract_tracker.mailbot.bot import Bot
from contract_tracker.mailbot.mail_source import Thread
from contract_tracker.models import ContractTerms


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
    stored = bot.store.contract(contract_id)
    if stored.status != "awaiting_review":
        raise ValueError(f"ct-{contract_id} is already {stored.status}; nothing was sent")
    try:
        extracted = json.loads(stored.extracted_json)
        terms = ContractTerms.model_validate({**extracted, **overrides})
    except ValidationError as error:
        raise ValueError(f"ct-{contract_id} is still incomplete, add --set for: {error}") from error
    thread = Thread(stored.message_id, stored.sender_address, stored.subject)
    bot.send_result(thread, terms, calendar_events(terms, bot.today()), extracted.get("notes", []), contract_id)
    bot.store.set_contract_status(contract_id, "approved")
