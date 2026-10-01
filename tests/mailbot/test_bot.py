import threading
import time
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

from contract_tracker.extraction import ExtractionError, SenderContext
from contract_tracker.mailbot.bot import MAX_ATTEMPTS, Bot
from contract_tracker.mailbot.config import MailbotConfig
from contract_tracker.mailbot.contract_text import Attachment
from contract_tracker.mailbot.mail_sender import OutgoingMail
from contract_tracker.mailbot.mail_source import IncomingMail
from contract_tracker.mailbot.store import Store
from contract_tracker.models import ExtractedTerms

QUOTE = "Avtalet löper i 36 månader och förlängs med 12 månader om det inte sägs upp senast tre månader före utgången."
GOOD_TERMS: dict[str, Any] = {
    "counterparty_name": "Städbolaget Glans AB",
    "effective_date": "2026-01-01",
    "initial_term_months": 36,
    "notice_period": {"value": 3, "unit": "months"},
    "auto_renews": True,
    "renewal_term_months": 12,
    "termination_clause_quote": QUOTE,
    "financial_milestones": [],
    "extension_option": None,
    "open_ended": False,
    "ambiguities": [],
    "notes": [],
    "extraction_confidence": 0.95,
}
MAIL = IncomingMail(
    message_id="<abc@kund.se>", sender_address="anna@kund.se", sender_name="Anna", subject="Avtal",
    body_text="Mvh Anna", headers={}, attachments=[Attachment("avtal.txt", QUOTE.encode())],
)


class FakeExtractor:
    def __init__(self, terms: dict[str, Any] | None = None, failures: int = 0) -> None:
        self.terms = terms or GOOD_TERMS
        self.failures = failures
        self.calls = 0

    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        self.calls += 1
        if self.calls <= self.failures:
            raise ExtractionError("rate limited")
        return ExtractedTerms.model_validate(self.terms)


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[OutgoingMail] = []

    def send(self, mail: OutgoingMail) -> None:
        self.sent.append(mail)


class FakeSource:
    def __init__(self, mails: list[IncomingMail]) -> None:
        self.mails = mails

    def fetch_new(self) -> list[IncomingMail]:
        return self.mails


def make_bot(tmp_path: Path, extractor: FakeExtractor | None = None) -> tuple[Bot, FakeSender]:
    config = MailbotConfig("bot@example.com", "op@example.com", ("@kund.se",), "cli", tmp_path / "db.sqlite3", 60, "bot@example.com", "INBOX")
    sender = FakeSender()
    bot = Bot(
        config, FakeSource([MAIL]), extractor or FakeExtractor(), sender, Store(config.database_path),
        today=lambda: date(2026, 10, 1),
    )
    return bot, sender


def test_clear_contract_gets_summary_and_one_invite_per_deadline(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path)
    bot.process(MAIL)
    assert [mail.invite is not None for mail in sender.sent] == [False, True, True]
    assert bot.store.message_status(MAIL.message_id) == "done"


def test_same_mail_is_not_answered_twice(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path)
    bot.run_once()
    bot.run_once()
    assert len(sender.sent) == 3


def test_unclear_contract_gets_review_reply_with_operator_copy(tmp_path: Path) -> None:
    unclear = {**GOOD_TERMS, "ambiguities": ["§5 och Bilaga 2 anger olika uppsägningstid"]}
    bot, sender = make_bot(tmp_path, FakeExtractor(unclear))
    bot.process(MAIL)
    [reply] = sender.sent
    assert reply.bcc == "op@example.com"
    [waiting] = bot.store.awaiting_review()
    assert waiting.sender_address == "anna@kund.se"


def test_missing_attachment_gets_unreadable_reply_without_extraction(tmp_path: Path) -> None:
    extractor = FakeExtractor()
    bot, sender = make_bot(tmp_path, extractor)
    bot.process(replace(MAIL, attachments=[]))
    assert extractor.calls == 0
    assert "kunde inte läsa" in sender.sent[0].body


def test_failed_extraction_is_retried_then_reported(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path, FakeExtractor(failures=MAX_ATTEMPTS))
    for _ in range(MAX_ATTEMPTS):
        bot.process(MAIL)
    [reply] = sender.sent
    assert "tekniskt fel" in reply.body
    assert bot.store.message_status(MAIL.message_id) == "failed"


def test_transient_failure_recovers_on_next_poll(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path, FakeExtractor(failures=1))
    bot.process(MAIL)
    assert sender.sent == []
    bot.process(MAIL)
    assert len(sender.sent) == 3


def test_sender_outside_allow_list_is_ignored(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path)
    bot.process(replace(MAIL, sender_address="stranger@gmail.com"))
    assert sender.sent == []


def test_auto_replies_and_own_mails_are_ignored(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path)
    bot.process(replace(MAIL, message_id="<1@x>", headers={"auto-submitted": "auto-replied"}))
    bot.process(replace(MAIL, message_id="<2@x>", headers={"precedence": "bulk"}))
    bot.process(replace(MAIL, message_id="<3@x>", sender_address="bot@example.com"))
    assert sender.sent == []


def test_notes_reach_the_customer_without_review(tmp_path: Path) -> None:
    noted = {**GOOD_TERMS, "notes": ["Priserna är fasta de första 12 månaderna."]}
    bot, sender = make_bot(tmp_path, FakeExtractor(noted))
    bot.process(MAIL)
    assert sender.sent[0].bcc is None
    assert "Priserna är fasta" in sender.sent[0].body


class SlowExtractor(FakeExtractor):
    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        time.sleep(0.3)
        return super().extract(contract_text, sender)


def test_parallel_bot_processes_do_not_answer_the_same_mail_twice(tmp_path: Path) -> None:
    senders: list[FakeSender] = []

    def poll() -> None:
        bot, sender = make_bot(tmp_path, SlowExtractor())
        senders.append(sender)
        bot.run_once()

    threads = [threading.Thread(target=poll) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sum(len(sender.sent) for sender in senders) == 3
