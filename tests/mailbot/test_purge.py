from datetime import datetime, timezone
from pathlib import Path

from contract_tracker.mailbot.purge import purge
from contract_tracker.mailbot.store import Store

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)
OLD = "2026-04-01T00:00:00+00:00"
RECENT = "2026-05-20T00:00:00+00:00"


class FakeArchive:
    def __init__(self, counts: dict[str, int] | None = None, failing: str | None = None) -> None:
        self.counts = counts or {}
        self.failing = failing
        self.counted: list[str] = []
        self.deleted: list[str] = []

    def count_conversation(self, message_id: str) -> int:
        self.counted.append(message_id)
        return self.counts.get(message_id, 2)

    def delete_conversation(self, message_id: str) -> int:
        if message_id == self.failing:
            raise OSError("connection lost")
        self.deleted.append(message_id)
        return self.counts.get(message_id, 2)


def store_with(tmp_path: Path, received: dict[str, str]) -> Store:
    store = Store(tmp_path / "db.sqlite3")
    for message_id, received_at in received.items():
        store.record_attempt(message_id, "anna@kund.se", "Avtal")
        store.mark_done(message_id)
        with store.connection:
            store.connection.execute(
                "UPDATE messages SET received_at = ? WHERE message_id = ?", (received_at, message_id)
            )
    return store


def test_dry_run_counts_in_gmail_and_deletes_nothing(tmp_path: Path) -> None:
    store = store_with(tmp_path, {"<old@x>": OLD, "<new@x>": RECENT})
    archive = FakeArchive()
    assert purge(store, archive, NOW, confirm=False) == [("<old@x>", 2)]
    assert archive.counted == ["<old@x>"]
    assert archive.deleted == []
    assert store.message_status("<old@x>") == "done"


def test_with_confirm_mail_and_rows_older_than_30_days_are_deleted(tmp_path: Path) -> None:
    store = store_with(tmp_path, {"<old@x>": OLD, "<new@x>": RECENT})
    archive = FakeArchive()
    assert purge(store, archive, NOW, confirm=True) == [("<old@x>", 2)]
    assert archive.deleted == ["<old@x>"]
    assert store.message_status("<old@x>") is None
    assert store.message_status("<new@x>") == "done"


def test_row_is_kept_when_gmail_has_nothing_to_delete(tmp_path: Path) -> None:
    store = store_with(tmp_path, {"<old@x>": OLD})
    assert purge(store, FakeArchive({"<old@x>": 0}), NOW, confirm=True) == [("<old@x>", 0)]
    assert store.message_status("<old@x>") == "done"


def test_rows_stay_when_the_mail_could_not_be_deleted(tmp_path: Path) -> None:
    store = store_with(tmp_path, {"<old@x>": OLD})
    try:
        purge(store, FakeArchive(failing="<old@x>"), NOW, confirm=True)
    except OSError:
        pass
    assert store.message_status("<old@x>") == "done"


def test_mail_without_its_own_message_id_is_left_for_a_person(tmp_path: Path) -> None:
    synthetic = "<0a1b@no-message-id>"
    store = store_with(tmp_path, {synthetic: OLD})
    archive = FakeArchive()
    assert purge(store, archive, NOW, confirm=True) == [(synthetic, 0)]
    assert archive.counted == [] and archive.deleted == []
    assert store.message_status(synthetic) == "done"
