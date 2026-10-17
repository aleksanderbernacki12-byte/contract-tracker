from datetime import date
from typing import Any

from contract_tracker.date_engine import calendar_events
from contract_tracker.mailbot.mail_source import Thread
from contract_tracker.mailbot.replies import (
    actionable_events,
    invite_mails,
    result_reply,
    review_reply,
    reason_text,
    technical_error_reply,
    unreadable_reply,
)
from contract_tracker.models import ContractTerms

THREAD = Thread("<abc@kund.se>", "anna@kund.se", "Fwd: Avtal städ")
TODAY = date(2026, 10, 1)


def terms(**overrides: Any) -> ContractTerms:
    fields: dict[str, Any] = {
        "counterparty_name": "Städbolaget Glans AB",
        "effective_date": date(2026, 1, 1),
        "initial_term_months": 36,
        "notice_period": {"value": 3, "unit": "months"},
        "auto_renews": True,
        "renewal_term_months": 12,
        "termination_clause_quote": "Avtalet löper i 36 månader.",
        "financial_milestones": [],
        "extension_option": None,
        "open_ended": False,
        "extraction_confidence": 0.95,
    }
    return ContractTerms.model_validate({**fields, **overrides})


def test_result_reply_summarises_terms_dates_and_quote() -> None:
    contract = terms()
    mail = result_reply(THREAD, contract, calendar_events(contract, TODAY), [])
    assert mail.to == "anna@kund.se"
    assert mail.subject == "Re: Fwd: Avtal städ"
    assert mail.in_reply_to == "<abc@kund.se>"
    assert "Städbolaget Glans AB" in mail.body
    assert "3 months" in mail.body
    assert "29 September 2028" in mail.body
    assert "Avtalet löper i 36 månader." in mail.body


def test_open_ended_contract_says_there_is_nothing_to_guard() -> None:
    contract = terms(open_ended=True, initial_term_months=None, auto_renews=False, renewal_term_months=None)
    mail = result_reply(THREAD, contract, calendar_events(contract, TODAY), [])
    assert "No date to watch" in mail.body


def test_actionable_events_skip_warnings_and_end_when_a_deadline_exists() -> None:
    events = calendar_events(terms(), TODAY)
    assert {event.kind for event in actionable_events(events)} == {"deadline"}


def test_fixed_term_contract_gets_its_end_date_as_actionable() -> None:
    contract = terms(auto_renews=False, notice_period=None, renewal_term_months=None)
    assert [event.kind for event in actionable_events(calendar_events(contract, TODAY))] == ["end"]


def test_one_invite_mail_per_actionable_date() -> None:
    mails = invite_mails(THREAD, calendar_events(terms(), TODAY), "ct-1", "bot@example.com")
    assert len(mails) == 2
    assert all(mail.invite is not None and mail.to == "anna@kund.se" for mail in mails)


def test_review_reply_lists_reasons_in_swedish_and_copies_operator() -> None:
    mail = review_reply(
        THREAD, "Återvinning Väst AB", ["ambiguity reported: §5 och Bilaga 2 motsäger varandra"], 12, "op@example.com"
    )
    assert mail.bcc == "op@example.com"
    assert "§5 och Bilaga 2 motsäger varandra" in mail.body
    assert "ct-12" in mail.body
    assert mail.invite is None


def test_gate_reasons_are_translated() -> None:
    assert reason_text("termination_clause_quote not found verbatim in source text").startswith("The quote")
    assert "not sure enough" in reason_text("extraction_confidence 0.6 below 0.85")
    assert "start date" in reason_text("effective_date: Input should be a valid date").lower()
    assert "do not fit together" in reason_text("terms: Value error, auto-renewing contract needs notice_period")
    assert "already passed" in reason_text("first deadline 2025-01-01 has already passed")


def test_unreadable_and_technical_error_replies() -> None:
    assert "saknade bilaga" in unreadable_reply(THREAD, "Mejlet saknade bilaga.").body
    error = technical_error_reply(THREAD, "op@example.com")
    assert error.bcc == "op@example.com" and "technical error" in error.body


def test_result_reply_includes_notes() -> None:
    contract = terms()
    mail = result_reply(THREAD, contract, calendar_events(contract, TODAY), ["Go-Live kan flytta startdatumet."])
    assert "Worth noting" in mail.body
    assert "Go-Live kan flytta startdatumet." in mail.body


def test_result_reply_without_notes_has_no_notes_section() -> None:
    contract = terms()
    assert "Worth noting" not in result_reply(THREAD, contract, calendar_events(contract, TODAY), []).body
