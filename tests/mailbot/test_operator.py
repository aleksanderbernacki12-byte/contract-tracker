import json
from datetime import date
from pathlib import Path

import pytest

from contract_tracker.mailbot.bot import Bot
from contract_tracker.mailbot.config import MailbotConfig
from contract_tracker.mailbot.operator import approve, parse_overrides, reply_due
from contract_tracker.mailbot.store import Store
from tests.mailbot.test_bot import GOOD_TERMS, FakeExtractor, FakeSender, FakeSource


def bot_with_waiting_contract(tmp_path: Path) -> tuple[Bot, FakeSender, int]:
    config = MailbotConfig("bot@example.com", "op@example.com", ("@kund.se",), "cli", tmp_path / "db.sqlite3", 60, "bot@example.com", "INBOX")
    sender = FakeSender()
    bot = Bot(
        config, FakeSource([]), FakeExtractor(), sender, Store(config.database_path), today=lambda: date(2026, 10, 1)
    )
    unclear = {**GOOD_TERMS, "notice_period": None, "ambiguities": ["§5 och Bilaga 2 motsäger varandra"]}
    contract_id = bot.store.save_contract(
        "<abc@kund.se>", "anna@kund.se", "Avtal", json.dumps(unclear), "needs_review", ["oklart"], "awaiting_review"
    )
    return bot, sender, contract_id


def test_overrides_parse_json_values_and_fall_back_to_text() -> None:
    assert parse_overrides(['notice_period={"value": 6, "unit": "months"}', "counterparty_name=Glans AB"]) == {
        "notice_period": {"value": 6, "unit": "months"},
        "counterparty_name": "Glans AB",
    }


def test_approve_with_correction_sends_result_and_invites(tmp_path: Path) -> None:
    bot, sender, contract_id = bot_with_waiting_contract(tmp_path)
    approve(bot, contract_id, {"notice_period": {"value": 6, "unit": "months"}})
    assert len(sender.sent) == 3
    assert "6 månader" in sender.sent[0].body
    assert bot.store.contract(contract_id).status == "approved"


def test_approve_without_needed_correction_is_refused(tmp_path: Path) -> None:
    bot, sender, contract_id = bot_with_waiting_contract(tmp_path)
    with pytest.raises(ValueError):
        approve(bot, contract_id, {})
    assert sender.sent == []


def test_approving_twice_sends_nothing_the_second_time(tmp_path: Path) -> None:
    bot, sender, contract_id = bot_with_waiting_contract(tmp_path)
    approve(bot, contract_id, {"notice_period": {"value": 6, "unit": "months"}})
    with pytest.raises(ValueError, match="already approved"):
        approve(bot, contract_id, {"notice_period": {"value": 6, "unit": "months"}})
    assert len(sender.sent) == 3


def test_approval_stores_the_corrected_terms_and_the_corrections(tmp_path: Path) -> None:
    bot, _, contract_id = bot_with_waiting_contract(tmp_path)
    approve(bot, contract_id, {"notice_period": {"value": 6, "unit": "months"}})
    stored = bot.store.contract(contract_id)
    assert stored.approved_json is not None and stored.approved_at is not None
    assert json.loads(stored.approved_json)["notice_period"] == {"value": 6, "unit": "months"}
    assert json.loads(stored.overrides_json or "") == {"notice_period": {"value": 6, "unit": "months"}}
    assert stored.replied_at is not None


def test_reply_is_due_two_working_days_after_the_local_receipt_date() -> None:
    # 22:30 UTC on Thursday is already Friday in Sweden, so the weekend pushes the reply to Tuesday.
    assert reply_due("2026-10-22T22:30:00+00:00") == date(2026, 10, 27)
