from datetime import datetime, timezone
from pathlib import Path

from contract_tracker.mailbot.purge import purge
from contract_tracker.mailbot.store import Store

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


class FakeArchive:
    def __init__(self, failing: str | None = None) -> None:
        self.deleted: list[str] = []
        self.failing = failing

    def delete_conversation(self, message_id: str) -> int:
        if message_id == self.failing:
            raise OSError("connection lost")
        self.deleted.append(message_id)
        return 2


def store_with_old_and_new(tmp_path: Path) -> Store:
    store = Store(tmp_path / "db.sqlite3")
    for message_id in ("<old@x>", "<new@x>"):
        store.record_attempt(message_id, "anna@kund.se", "Avtal")
        store.mark_done(message_id)
    with store.connection:
        store.connection.execute(
            "UPDATE messages SET received_at = '2026-04-01T00:00:00+00:00' WHERE message_id = '<old@x>'"
        )
        store.connection.execute(
            "UPDATE messages SET received_at = '2026-05-20T00:00:00+00:00' WHERE message_id = '<new@x>'"
        )
    return store


def test_without_confirm_nothing_is_deleted(tmp_path: Path) -> None:
    store = store_with_old_and_new(tmp_path)
    archive = FakeArchive()
    assert purge(store, archive, NOW, confirm=False) == ["<old@x>"]
    assert archive.deleted == []
    assert store.message_status("<old@x>") == "done"


def test_with_confirm_mail_and_rows_older_than_30_days_are_deleted(tmp_path: Path) -> None:
    store = store_with_old_and_new(tmp_path)
    archive = FakeArchive()
    assert purge(store, archive, NOW, confirm=True) == ["<old@x>"]
    assert archive.deleted == ["<old@x>"]
    assert store.message_status("<old@x>") is None
    assert store.message_status("<new@x>") == "done"


def test_rows_stay_when_the_mail_could_not_be_deleted(tmp_path: Path) -> None:
    store = store_with_old_and_new(tmp_path)
    try:
        purge(store, FakeArchive(failing="<old@x>"), NOW, confirm=True)
    except OSError:
        pass
    assert store.message_status("<old@x>") == "done"
