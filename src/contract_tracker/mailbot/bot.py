import fcntl
import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date

from contract_tracker.calendar_export import event_uid
from contract_tracker.date_engine import CalendarEvent, calendar_events
from contract_tracker.extraction import ExtractionError, Extractor, SenderContext
from contract_tracker.mailbot.config import MailbotConfig, is_allowed
from contract_tracker.mailbot.contract_text import Unreadable, contract_text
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
from contract_tracker.mailbot.store import Store
from contract_tracker.models import ContractTerms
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

    def run_forever(self) -> None:
        while True:
            self.run_once()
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
        if self.config.pilot:
            contract_id = self.store.save_contract(
                mail.message_id, mail.sender_address, mail.subject, extracted.model_dump_json(),
                "needs_review" if decision.needs_review else "ok", [PILOT_REVIEW_REASON, *decision.reasons],
                "awaiting_review",
            )
            self.sender.send(received_reply(thread, contract_id, self.config.operator_address))
            self.store.mark_done(mail.message_id)
            return
        if decision.needs_review:
            contract_id = self.store.save_contract(
                mail.message_id, mail.sender_address, mail.subject, extracted.model_dump_json(),
                "needs_review", decision.reasons, "awaiting_review",
            )
            self.sender.send(
                review_reply(thread, extracted.counterparty_name, decision.reasons, contract_id,
                             self.config.operator_address)
            )
            self.store.mark_done(mail.message_id)
            return
        terms = ContractTerms.model_validate(extracted.model_dump())
        contract_id = self.store.save_contract(
            mail.message_id, mail.sender_address, mail.subject, extracted.model_dump_json(), "ok", [], "sent",
        )
        self.send_result(thread, terms, calendar_events(terms, self.today()), extracted.notes, contract_id)
        self.store.mark_done(mail.message_id)

    def send_result(
        self, thread: Thread, terms: ContractTerms, events: list[CalendarEvent], notes: list[str], contract_id: int
    ) -> None:
        # Each mail is logged right after it leaves, so a retry sends only what is missing. A crash between send and
        # log resends that one mail: a duplicate is better than a customer missing a deadline.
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


def is_automated(mail: IncomingMail) -> bool:
    return (
        mail.headers.get("auto-submitted", "no").lower() != "no"
        or mail.headers.get("precedence", "").lower() in BULK_PRECEDENCE
        or "x-autoreply" in mail.headers
        or "x-autorespond" in mail.headers
    )
