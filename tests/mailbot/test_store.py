from datetime import date
from pathlib import Path

from contract_tracker.date_engine import CalendarEvent
from contract_tracker.mailbot.store import Store


def test_unknown_message_has_no_status(tmp_path: Path) -> None:
    assert Store(tmp_path / "db.sqlite3").message_status("<a@x>") is None


def test_attempts_are_counted_per_message(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    assert store.record_attempt("<a@x>", "anna@kund.se", "Avtal") == 1
    assert store.record_attempt("<a@x>", "anna@kund.se", "Avtal") == 2
    assert store.message_status("<a@x>") == "pending"


def test_done_and_failed_are_remembered_across_connections(tmp_path: Path) -> None:
    path = tmp_path / "db.sqlite3"
    store = Store(path)
    store.record_attempt("<a@x>", "anna@kund.se", "Avtal")
    store.mark_done("<a@x>")
    store.record_attempt("<b@x>", "anna@kund.se", "Avtal 2")
    store.mark_failed("<b@x>")
    reopened = Store(path)
    assert reopened.message_status("<a@x>") == "done"
    assert reopened.message_status("<b@x>") == "failed"


def test_contract_round_trip_and_review_queue(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    contract_id = store.save_contract(
        message_id="<a@x>", sender_address="anna@kund.se", subject="Avtal",
        extracted_json='{"counterparty_name": "Glans AB"}', decision="needs_review",
        reasons=["Oklart"], status="awaiting_review",
    )
    [waiting] = store.awaiting_review()
    assert waiting.id == contract_id
    assert waiting.reasons == ["Oklart"]
    store.set_contract_status(contract_id, "approved")
    assert store.awaiting_review() == []
    assert store.contract(contract_id).status == "approved"


def test_sent_events_are_recorded(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    event = CalendarEvent(date=date(2028, 9, 29), kind="deadline", title="T", period=0)
    store.record_sent_event(contract_id=1, event=event, uid="uid-1")
    assert store.sent_event_uids(1) == ["uid-1"]
