import fcntl
import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date

from contract_tracker.calendar_export import event_uid
from contract_tracker.date_engine import calendar_events
from contract_tracker.extraction import ExtractionError, Extractor, SenderContext
from contract_tracker.mailbot.config import MailbotConfig, is_allowed
from contract_tracker.mailbot.contract_text import Unreadable, contract_text
from contract_tracker.mailbot.health import Health
from contract_tracker.mailbot.mail_sender import MailSender
from contract_tracker.mailbot.mail_source import IncomingMail, MailSource, Thread
from contract_tracker.mailbot.replies import (
    actionable_events,
    invite_mails,
    received_reply,
    result_reply,
    review_reply,
    technical_error_reply,
    unreadable_reply,
)
from contract_tracker.mailbot.sender_auth import is_authentic
from contract_tracker.mailbot.store import ContractStatus, Store, StoredContract
from contract_tracker.models import ContractTerms, ExtractedTerms
from contract_tracker.review_gate import ReviewDecision, review

MAX_ATTEMPTS = 3
BULK_PRECEDENCE = ("bulk", "auto_reply", "list", "junk")
PILOT_REVIEW_REASON = "pilot: a person reviews every answer before it is sent"

logger = logging.getLogger(__name__)


@dataclass
class Bot:
    config: MailbotConfig
    source: MailSource
    extractor: Extractor
    sender: MailSender
    store: Store
    today: Callable[[], date] = field(default=date.today)

    def run_forever(self, health: Health | None = None) -> None:
        while True:
            # A failed poll (network, Gmail login) used to kill the process; now it is counted and the loop goes on.
            try:
                self.run_once()
            except Exception as error:
                logger.exception("poll failed")
                if health is not None:
                    health.failure(error)
            else:
                if health is not None:
                    health.success()
            time.sleep(self.config.poll_interval_seconds)

    @contextmanager
    def exclusive(self) -> Iterator[None]:
        # The launchd loop, a manual `once` and `approve` share the database; the lock keeps them from answering twice.
        with open(f"{self.config.database_path}.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def run_once(self) -> None:
        with self.exclusive():
            for mail in self.source.fetch_new(self.wants):
                # One broken mail must not stop the ones after it; it is retried and given up after MAX_ATTEMPTS.
                try:
                    self.process(mail)
                except Exception:
                    logger.exception("could not process %s", mail.message_id)

    def is_customer(self, sender_address: str) -> bool:
        return sender_address != self.config.bot_address.lower() and is_allowed(
            sender_address, self.config.allowed_senders
        )

    def wants(self, message_id: str, sender_address: str) -> bool:
        return self.is_customer(sender_address) and self.store.message_status(message_id) not in ("done", "failed")

    def process(self, mail: IncomingMail) -> None:
        if not self.is_customer(mail.sender_address) or self.store.message_status(mail.message_id) in ("done", "failed"):
            return
        if is_automated(mail):
            # Never answered, but marked done so the inbox position moves past it instead of waiting on it forever.
            self.store.record_attempt(mail.message_id, mail.sender_address, mail.subject)
            self.store.mark_done(mail.message_id)
            return
        if not is_authentic(mail.headers.get("authentication-results"), mail.sender_address, self.config.login_address):
            # Someone wrote a customer's address in From. Never reply: the answer would carry their text to the customer.
            logger.warning("ignoring %s: %s failed sender authentication", mail.message_id, mail.sender_address)
            self.store.record_attempt(mail.message_id, mail.sender_address, mail.subject)
            self.store.mark_failed(mail.message_id)
            return
        attempts = self.store.record_attempt(mail.message_id, mail.sender_address, mail.subject)
        thread = mail.thread()
        if attempts > MAX_ATTEMPTS:
            self.sender.send(technical_error_reply(thread, self.config.operator_address))
            self.store.mark_failed(mail.message_id)
            return
        existing = self.store.contract_for_message(mail.message_id)
        if existing is not None:
            # A retry after a failed send: the reading is already decided, and a second model call could disagree
            # with the summary the customer already has.
            self.answer(existing, thread)
            self.store.mark_done(mail.message_id)
            return
        text = contract_text(mail.attachments)
        if isinstance(text, Unreadable):
            self.sender.send(unreadable_reply(thread, text.reason))
            self.store.mark_done(mail.message_id)
            return
        try:
            extracted = self.extractor.extract(text.text, SenderContext(mail.sender_address, mail.sender_name, mail.body_text))
        except ExtractionError:
            if attempts >= MAX_ATTEMPTS:
                self.sender.send(technical_error_reply(thread, self.config.operator_address))
                self.store.mark_failed(mail.message_id)
            return
        decision = ReviewDecision([*text.omitted, *review(extracted, text.text, self.today()).reasons])
        status: ContractStatus
        if self.config.pilot:
            reasons, status = [PILOT_REVIEW_REASON, *decision.reasons], "awaiting_review"
        elif decision.needs_review:
            reasons, status = decision.reasons, "awaiting_review"
        else:
            reasons, status = [], "sent"
        contract_id = self.store.save_contract(
            mail.message_id, mail.sender_address, mail.subject, extracted.model_dump_json(),
            "needs_review" if decision.needs_review else "ok", reasons, status,
        )
        self.answer(self.store.contract(contract_id), thread)
        self.store.mark_done(mail.message_id)

    def answer(self, contract: StoredContract, thread: Thread) -> None:
        extracted = ExtractedTerms.model_validate_json(contract.extracted_json)
        if contract.status == "awaiting_review" and self.config.pilot:
            self.sender.send(received_reply(thread, contract.id, self.config.operator_address))
        elif contract.status == "awaiting_review":
            self.sender.send(
                review_reply(thread, extracted.counterparty_name, contract.reasons, contract.id,
                             self.config.operator_address)
            )
        elif contract.status == "sent":
            terms = ContractTerms.model_validate(extracted.model_dump())
            self.send_result(thread, terms, extracted.notes, contract.id)

    def send_result(self, thread: Thread, terms: ContractTerms, notes: list[str], contract_id: int) -> None:
        # The plan is fixed when delivery starts, so a resumed delivery repeats the same dates even after a deadline
        # has rolled into a new period. Each mail is logged right after it leaves, so a retry sends only what is
        # missing; a crash between send and log resends that one mail, as a duplicate beats a missed deadline.
        events = self.store.planned_events(contract_id)
        if events is None:
            events = calendar_events(terms, self.today())
            self.store.plan_events(contract_id, events)
        reference = f"ct-{contract_id}"
        if self.store.contract(contract_id).replied_at is None:
            self.sender.send(result_reply(thread, terms, events, notes))
            self.store.mark_replied(contract_id)
        already_sent = set(self.store.sent_event_uids(contract_id))
        invites = invite_mails(thread, events, reference, self.config.bot_address)
        for event, invite in zip(actionable_events(events), invites, strict=True):
            uid = event_uid(reference, event)
            if uid not in already_sent:
                self.sender.send(invite)
                self.store.record_sent_event(contract_id, event, uid)
        self.store.mark_delivered(contract_id)


def is_automated(mail: IncomingMail) -> bool:
    return (
        mail.headers.get("auto-submitted", "no").lower() != "no"
        or mail.headers.get("precedence", "").lower() in BULK_PRECEDENCE
        or "x-autoreply" in mail.headers
        or "x-autorespond" in mail.headers
    )
