import sqlite3
from datetime import date
from pathlib import Path

import pytest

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
    assert waiting.created_at.startswith(str(date.today().year))
    store.set_contract_status(contract_id, "approved")
    assert store.awaiting_review() == []
    assert store.contract(contract_id).status == "approved"


def test_sent_events_are_recorded(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    event = CalendarEvent(date=date(2028, 9, 29), kind="deadline", title="T", period=0)
    store.record_sent_event(contract_id=1, event=event, uid="uid-1")
    assert store.sent_event_uids(1) == ["uid-1"]


OLD = "2026-01-01T00:00:00+00:00"
CUTOFF = "2026-06-01T00:00:00+00:00"


def finished_message(store: Store, message_id: str) -> None:
    store.record_attempt(message_id, "anna@kund.se", "Avtal")
    store.mark_done(message_id)


def age_everything(store: Store) -> None:
    with store.connection:
        store.connection.execute("UPDATE messages SET received_at = ?", (OLD,))
        store.connection.execute("UPDATE contracts SET created_at = ?", (OLD,))
        store.connection.execute("UPDATE sent_events SET sent_at = ?", (OLD,))


def test_old_finished_message_is_purgeable(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<a@x>")
    age_everything(store)
    assert store.purgeable_messages(CUTOFF) == ["<a@x>"]


def test_recent_and_pending_messages_are_kept(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<recent@x>")
    store.record_attempt("<pending@x>", "anna@kund.se", "Avtal")
    with store.connection:
        store.connection.execute("UPDATE messages SET received_at = ? WHERE message_id = '<pending@x>'", (OLD,))
    assert store.purgeable_messages(CUTOFF) == []


def test_message_awaiting_review_is_kept_however_old(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<a@x>")
    store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "awaiting_review")
    age_everything(store)
    assert store.purgeable_messages(CUTOFF) == []


def test_a_recent_reply_keeps_an_old_message(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<a@x>")
    contract_id = store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "approved")
    age_everything(store)
    store.record_sent_event(contract_id, CalendarEvent(date=date(2028, 9, 29), kind="deadline", title="Säg upp", period=0), "uid-1")
    assert store.purgeable_messages(CUTOFF) == []


def test_delete_message_removes_its_contract_and_events(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    finished_message(store, "<a@x>")
    contract_id = store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "sent")
    store.record_sent_event(contract_id, CalendarEvent(date=date(2028, 9, 29), kind="deadline", title="Säg upp", period=0), "uid-1")
    store.delete_message("<a@x>")
    assert store.message_status("<a@x>") is None
    assert store.sent_event_uids(contract_id) == []
    with pytest.raises(KeyError):
        store.contract(contract_id)


def test_saving_a_contract_again_for_the_same_mail_keeps_the_first(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    first = store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "awaiting_review")
    again = store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "awaiting_review")
    assert again == first
    assert [contract.id for contract in store.awaiting_review()] == [first]


def test_a_database_from_before_approvals_were_stored_is_upgraded(tmp_path: Path) -> None:
    path = tmp_path / "db.sqlite3"
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE contracts (id INTEGER PRIMARY KEY AUTOINCREMENT, message_id TEXT NOT NULL,"
            " sender_address TEXT NOT NULL, subject TEXT NOT NULL, extracted_json TEXT NOT NULL,"
            " decision TEXT NOT NULL, reasons_json TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL)"
        )
        connection.execute("INSERT INTO contracts VALUES (1, '<a@x>', 'a@kund.se', 'Avtal', '{}', 'ok', '[]', 'sent', 'x')")
    stored = Store(path).contract(1)
    assert stored.status == "sent" and stored.approved_json is None


def test_the_database_itself_refuses_a_second_contract_for_one_mail(tmp_path: Path) -> None:
    store = Store(tmp_path / "db.sqlite3")
    store.save_contract("<a@x>", "anna@kund.se", "Avtal", "{}", "ok", [], "sent")
    with pytest.raises(sqlite3.IntegrityError):
        store.connection.execute(
            "INSERT INTO contracts (message_id, sender_address, subject, extracted_json, decision, reasons_json,"
            " status, created_at) VALUES ('<a@x>', 'a', 's', '{}', 'ok', '[]', 'sent', 'x')"
        )
