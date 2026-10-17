import threading
import time
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from contract_tracker.extraction import ExtractionError, SenderContext
from contract_tracker.mailbot.bot import MAX_ATTEMPTS, PILOT_REVIEW_REASON, Bot
from contract_tracker.mailbot.config import MailbotConfig
from contract_tracker.mailbot.contract_text import Attachment
from contract_tracker.mailbot.mail_sender import OutgoingMail
from contract_tracker.mailbot.mail_source import IncomingMail, WantedMail
from contract_tracker.mailbot.operator import approve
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
    body_text="Mvh Anna", headers={"authentication-results": "mx.google.com; dmarc=pass header.from=kund.se"},
    attachments=[Attachment("avtal.txt", QUOTE.encode())],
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

    def fetch_new(self, wanted: WantedMail) -> list[IncomingMail]:
        return self.mails


def make_bot(tmp_path: Path, extractor: FakeExtractor | None = None, pilot: bool = False) -> tuple[Bot, FakeSender]:
    config = MailbotConfig(
        "bot@example.com", "op@example.com", ("@kund.se",), "api" if pilot else "cli", tmp_path / "db.sqlite3", 60,
        "bot@example.com", "INBOX", pilot,
    )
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
    assert "could not read" in sender.sent[0].body


def test_failed_extraction_is_retried_then_reported(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path, FakeExtractor(failures=MAX_ATTEMPTS))
    for _ in range(MAX_ATTEMPTS):
        bot.process(MAIL)
    [reply] = sender.sent
    assert "technical error" in reply.body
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


def test_an_ignored_auto_reply_is_not_wanted_again(tmp_path: Path) -> None:
    bot, _ = make_bot(tmp_path)
    bot.process(replace(MAIL, headers={**MAIL.headers, "auto-submitted": "auto-replied"}))
    assert not bot.wants(MAIL.message_id, MAIL.sender_address)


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


def test_pilot_holds_a_clear_contract_and_only_acknowledges(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path, pilot=True)
    bot.process(MAIL)
    [acknowledgement] = sender.sent
    assert acknowledgement.invite is None
    assert "a person checks every answer" in acknowledgement.body
    assert acknowledgement.bcc == "op@example.com"
    [waiting] = bot.store.awaiting_review()
    assert waiting.reasons == [PILOT_REVIEW_REASON]
    assert bot.store.message_status(MAIL.message_id) == "done"


def test_pilot_does_not_send_model_text_for_an_unclear_contract(tmp_path: Path) -> None:
    ambiguity = "§5 och Bilaga 2 anger olika uppsägningstid"
    bot, sender = make_bot(tmp_path, FakeExtractor({**GOOD_TERMS, "ambiguities": [ambiguity]}), pilot=True)
    bot.process(MAIL)
    [acknowledgement] = sender.sent
    assert ambiguity not in acknowledgement.body
    [waiting] = bot.store.awaiting_review()
    assert waiting.reasons[0] == PILOT_REVIEW_REASON
    assert any(ambiguity in reason for reason in waiting.reasons)


def test_approving_a_pilot_contract_sends_the_summary_and_invites(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path, pilot=True)
    bot.process(MAIL)
    [waiting] = bot.store.awaiting_review()
    approve(bot, waiting.id, {})
    assert [mail.invite is not None for mail in sender.sent] == [False, False, True, True]
    assert bot.store.awaiting_review() == []


class CrashingExtractor(FakeExtractor):
    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        if "KRASCH" in contract_text:
            raise RuntimeError("unexpected bug")
        return super().extract(contract_text, sender)


def test_a_mail_that_crashes_does_not_stop_the_mails_after_it(tmp_path: Path) -> None:
    broken = replace(MAIL, message_id="<broken@kund.se>", attachments=[Attachment("avtal.txt", b"KRASCH")])
    bot, sender = make_bot(tmp_path, CrashingExtractor())
    bot.source = FakeSource([broken, MAIL])
    bot.run_once()
    assert bot.store.message_status(MAIL.message_id) == "done"
    assert bot.store.message_status(broken.message_id) == "pending"


def test_a_mail_that_keeps_crashing_is_reported_and_given_up(tmp_path: Path) -> None:
    broken = replace(MAIL, attachments=[Attachment("avtal.txt", b"KRASCH")])
    bot, sender = make_bot(tmp_path, CrashingExtractor())
    bot.source = FakeSource([broken])
    for _ in range(MAX_ATTEMPTS + 1):
        bot.run_once()
    [reply] = sender.sent
    assert "technical error" in reply.body
    assert bot.store.message_status(broken.message_id) == "failed"


def test_only_unanswered_mail_from_allowed_senders_is_downloaded(tmp_path: Path) -> None:
    bot, _ = make_bot(tmp_path)
    assert bot.wants(MAIL.message_id, MAIL.sender_address)
    assert not bot.wants("<x@gmail.com>", "stranger@gmail.com")
    assert not bot.wants("<own@example.com>", "bot@example.com")
    bot.process(MAIL)
    assert not bot.wants(MAIL.message_id, MAIL.sender_address)


def test_a_forged_customer_address_is_not_answered(tmp_path: Path) -> None:
    forged = replace(MAIL, headers={"authentication-results": "mx.google.com; dmarc=fail header.from=kund.se"})
    extractor = FakeExtractor()
    bot, sender = make_bot(tmp_path, extractor)
    bot.process(forged)
    assert sender.sent == [] and extractor.calls == 0
    assert bot.store.message_status(forged.message_id) == "failed"


class FailingOnceSender(FakeSender):
    def __init__(self) -> None:
        super().__init__()
        self.failed = False

    def send(self, mail: OutgoingMail) -> None:
        if not self.failed:
            self.failed = True
            raise OSError("smtp unavailable")
        super().send(mail)


def test_a_pilot_retry_after_a_send_failure_keeps_one_contract(tmp_path: Path) -> None:
    bot, _ = make_bot(tmp_path, pilot=True)
    bot.sender = FailingOnceSender()
    bot.run_once()
    bot.run_once()
    assert len(bot.store.awaiting_review()) == 1


def test_an_omitted_attachment_holds_a_clear_contract_for_review(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path)
    bot.process(replace(MAIL, attachments=[*MAIL.attachments, Attachment("tillagg.docx", b"PK\x03\x04")]))
    [reply] = sender.sent
    assert reply.invite is None
    [waiting] = bot.store.awaiting_review()
    assert "tillagg.docx: format not read" in waiting.reasons


class FailingSecondSendSender(FakeSender):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def send(self, mail: OutgoingMail) -> None:
        self.calls += 1
        if self.calls == 2:
            raise OSError("smtp dropped the connection")
        super().send(mail)


def test_a_retry_after_a_partial_send_sends_only_what_is_missing(tmp_path: Path) -> None:
    bot, _ = make_bot(tmp_path)
    sender = FailingSecondSendSender()
    bot.sender = sender
    bot.run_once()
    bot.run_once()
    assert [mail.invite is not None for mail in sender.sent] == [False, True, True]
    assert bot.store.message_status(MAIL.message_id) == "done"


def test_an_interrupted_approval_is_resumed_without_repeating_mails(tmp_path: Path) -> None:
    bot, _ = make_bot(tmp_path, pilot=True)
    bot.process(MAIL)
    [waiting] = bot.store.awaiting_review()
    sender = FailingSecondSendSender()
    bot.sender = sender
    with pytest.raises(OSError):
        approve(bot, waiting.id, {})
    approve(bot, waiting.id, {})
    assert [mail.invite is not None for mail in sender.sent] == [False, True, True]


class ChangingExtractor(FakeExtractor):
    def extract(self, contract_text: str, sender: SenderContext) -> ExtractedTerms:
        self.calls += 1
        notice = 3 if self.calls == 1 else 6
        return ExtractedTerms.model_validate({**GOOD_TERMS, "notice_period": {"value": notice, "unit": "months"}})


def test_a_retry_resumes_the_first_reading_instead_of_asking_the_model_again(tmp_path: Path) -> None:
    extractor = ChangingExtractor()
    bot, _ = make_bot(tmp_path, extractor)
    sender = FailingSecondSendSender()
    bot.sender = sender
    bot.run_once()
    bot.run_once()
    assert extractor.calls == 1
    summary, *invites = sender.sent
    assert "3 months" in summary.body
    assert len(invites) == 2


def test_rerunning_a_finished_approval_after_a_new_period_sends_nothing(tmp_path: Path) -> None:
    bot, sender = make_bot(tmp_path, pilot=True)
    bot.process(MAIL)
    [waiting] = bot.store.awaiting_review()
    approve(bot, waiting.id, {})
    sent_before = len(sender.sent)
    bot.today = lambda: date(2028, 11, 1)
    approve(bot, waiting.id, {})
    assert len(sender.sent) == sent_before


def test_an_approval_cut_off_mid_delivery_is_listed_until_it_is_finished(tmp_path: Path) -> None:
    bot, _ = make_bot(tmp_path, pilot=True)
    bot.process(MAIL)
    [waiting] = bot.store.awaiting_review()
    bot.sender = FailingSecondSendSender()
    with pytest.raises(OSError):
        approve(bot, waiting.id, {})
    assert [contract.id for contract in bot.store.undelivered()] == [waiting.id]
    approve(bot, waiting.id, {})
    assert bot.store.undelivered() == []
