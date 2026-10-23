import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Literal

from contract_tracker.date_engine import CalendarEvent

MessageStatus = Literal["pending", "done", "failed"]
ContractStatus = Literal["sent", "awaiting_review", "approved"]
Decision = Literal["ok", "needs_review"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    message_id TEXT PRIMARY KEY,
    sender_address TEXT NOT NULL,
    subject TEXT NOT NULL,
    received_at TEXT NOT NULL,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS contracts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT NOT NULL,
    sender_address TEXT NOT NULL,
    subject TEXT NOT NULL,
    extracted_json TEXT NOT NULL,
    decision TEXT NOT NULL,
    reasons_json TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    replied_at TEXT,
    approved_json TEXT,
    overrides_json TEXT,
    approved_at TEXT,
    planned_events_json TEXT,
    delivered_at TEXT
);
CREATE TABLE IF NOT EXISTS sent_events (
    contract_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    period INTEGER NOT NULL,
    date TEXT NOT NULL,
    uid TEXT NOT NULL,
    sent_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mailbox_cursor (
    folder TEXT PRIMARY KEY,
    uid_validity TEXT NOT NULL,
    next_uid INTEGER NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS contracts_message_id ON contracts (message_id);
CREATE UNIQUE INDEX IF NOT EXISTS sent_events_contract_uid ON sent_events (contract_id, uid);
"""
ADDED_CONTRACT_COLUMNS = (
    "replied_at", "approved_json", "overrides_json", "approved_at", "planned_events_json", "delivered_at",
)
CONTRACT_COLUMNS = (
    "id, message_id, sender_address, subject, extracted_json, decision, reasons_json, status,"
    " replied_at, approved_json, overrides_json, approved_at, planned_events_json, delivered_at, created_at"
)


@dataclass(frozen=True)
class StoredContract:
    id: int
    message_id: str
    sender_address: str
    subject: str
    extracted_json: str
    decision: Decision
    reasons: list[str]
    status: ContractStatus
    replied_at: str | None
    approved_json: str | None
    overrides_json: str | None
    approved_at: str | None
    planned_events_json: str | None
    delivered_at: str | None
    created_at: str


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, path: Path) -> None:
        self.connection = sqlite3.connect(path)
        self.connection.executescript(SCHEMA)
        existing = {row[1] for row in self.connection.execute("PRAGMA table_info(contracts)")}
        with self.connection:
            for column in ADDED_CONTRACT_COLUMNS:
                if column not in existing:
                    self.connection.execute(f"ALTER TABLE contracts ADD COLUMN {column} TEXT")

    def message_status(self, message_id: str) -> MessageStatus | None:
        row = self.connection.execute("SELECT status FROM messages WHERE message_id = ?", (message_id,)).fetchone()
        return row[0] if row else None

    def record_attempt(self, message_id: str, sender_address: str, subject: str) -> int:
        with self.connection:
            self.connection.execute(
                "INSERT INTO messages VALUES (?, ?, ?, ?, 'pending', 0) ON CONFLICT(message_id) DO NOTHING",
                (message_id, sender_address, subject, now()),
            )
            self.connection.execute("UPDATE messages SET attempts = attempts + 1 WHERE message_id = ?", (message_id,))
        row = self.connection.execute("SELECT attempts FROM messages WHERE message_id = ?", (message_id,)).fetchone()
        attempts: int = row[0]
        return attempts

    def mark_done(self, message_id: str) -> None:
        self.set_message_status(message_id, "done")

    def mark_failed(self, message_id: str) -> None:
        self.set_message_status(message_id, "failed")

    def set_message_status(self, message_id: str, status: MessageStatus) -> None:
        with self.connection:
            self.connection.execute("UPDATE messages SET status = ? WHERE message_id = ?", (status, message_id))

    def save_contract(
        self,
        message_id: str,
        sender_address: str,
        subject: str,
        extracted_json: str,
        decision: Decision,
        reasons: list[str],
        status: ContractStatus,
    ) -> int:
        # A mail retried after a failed send must not leave a second contract behind.
        with self.connection:
            self.connection.execute(
                "INSERT INTO contracts (message_id, sender_address, subject, extracted_json, decision, reasons_json,"
                " status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(message_id) DO NOTHING",
                (message_id, sender_address, subject, extracted_json, decision, json.dumps(reasons), status, now()),
            )
        row = self.connection.execute("SELECT id FROM contracts WHERE message_id = ?", (message_id,)).fetchone()
        contract_id: int = row[0]
        return contract_id

    def contract(self, contract_id: int) -> StoredContract:
        row = self.connection.execute(
            f"SELECT {CONTRACT_COLUMNS} FROM contracts WHERE id = ?", (contract_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"no contract with id {contract_id}")
        return to_contract(row)

    def contract_for_message(self, message_id: str) -> StoredContract | None:
        row = self.connection.execute(
            f"SELECT {CONTRACT_COLUMNS} FROM contracts WHERE message_id = ?", (message_id,)
        ).fetchone()
        return to_contract(row) if row else None

    def awaiting_review(self) -> list[StoredContract]:
        rows = self.connection.execute(
            f"SELECT {CONTRACT_COLUMNS} FROM contracts WHERE status = 'awaiting_review' ORDER BY id"
        ).fetchall()
        return [to_contract(row) for row in rows]

    def set_contract_status(self, contract_id: int, status: ContractStatus) -> None:
        with self.connection:
            self.connection.execute("UPDATE contracts SET status = ? WHERE id = ?", (status, contract_id))

    def approve_contract(self, contract_id: int, approved_json: str, overrides_json: str) -> None:
        with self.connection:
            cursor = self.connection.execute(
                "UPDATE contracts SET status = 'approved', approved_json = ?, overrides_json = ?, approved_at = ?"
                " WHERE id = ? AND status = 'awaiting_review'",
                (approved_json, overrides_json, now(), contract_id),
            )
        if cursor.rowcount != 1:
            raise ValueError(f"ct-{contract_id} is no longer awaiting review; nothing was sent")

    def undelivered(self) -> list[StoredContract]:
        rows = self.connection.execute(
            f"SELECT {CONTRACT_COLUMNS} FROM contracts"
            " WHERE planned_events_json IS NOT NULL AND delivered_at IS NULL ORDER BY id"
        ).fetchall()
        return [to_contract(row) for row in rows]

    def planned_events(self, contract_id: int) -> list[CalendarEvent] | None:
        planned_json = self.contract(contract_id).planned_events_json
        if planned_json is None:
            return None
        return [
            CalendarEvent(date.fromisoformat(item["date"]), item["kind"], item["title"], item["period"])
            for item in json.loads(planned_json)
        ]

    def plan_events(self, contract_id: int, events: list[CalendarEvent]) -> None:
        planned = [
            {"date": event.date.isoformat(), "kind": event.kind, "title": event.title, "period": event.period}
            for event in events
        ]
        with self.connection:
            self.connection.execute(
                "UPDATE contracts SET planned_events_json = ? WHERE id = ?", (json.dumps(planned), contract_id)
            )

    def mark_delivered(self, contract_id: int) -> None:
        with self.connection:
            self.connection.execute("UPDATE contracts SET delivered_at = ? WHERE id = ?", (now(), contract_id))

    def mark_replied(self, contract_id: int) -> None:
        with self.connection:
            self.connection.execute("UPDATE contracts SET replied_at = ? WHERE id = ?", (now(), contract_id))

    def record_sent_event(self, contract_id: int, event: CalendarEvent, uid: str) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO sent_events VALUES (?, ?, ?, ?, ?, ?)",
                (contract_id, event.kind, event.period, event.date.isoformat(), uid, now()),
            )

    def sent_event_uids(self, contract_id: int) -> list[str]:
        rows = self.connection.execute("SELECT uid FROM sent_events WHERE contract_id = ?", (contract_id,)).fetchall()
        return [row[0] for row in rows]

    def mailbox_cursor(self, folder: str) -> tuple[str, int] | None:
        row = self.connection.execute(
            "SELECT uid_validity, next_uid FROM mailbox_cursor WHERE folder = ?", (folder,)
        ).fetchone()
        return (row[0], row[1]) if row else None

    def save_mailbox_cursor(self, folder: str, uid_validity: str, next_uid: int) -> None:
        with self.connection:
            self.connection.execute(
                "INSERT INTO mailbox_cursor VALUES (?, ?, ?)"
                " ON CONFLICT(folder) DO UPDATE SET uid_validity = excluded.uid_validity, next_uid = excluded.next_uid",
                (folder, uid_validity, next_uid),
            )

    def purgeable_messages(self, cutoff: str) -> list[str]:
        rows = self.connection.execute(
            """
            SELECT message_id FROM messages AS message
            WHERE status IN ('done', 'failed')
              AND NOT EXISTS (
                  SELECT 1 FROM contracts
                  WHERE contracts.message_id = message.message_id AND contracts.status = 'awaiting_review'
              )
              AND MAX(
                  received_at,
                  COALESCE((SELECT MAX(MAX(created_at, COALESCE(replied_at, ''))) FROM contracts
                            WHERE contracts.message_id = message.message_id), ''),
                  COALESCE((SELECT MAX(sent_at) FROM sent_events
                            JOIN contracts ON contracts.id = sent_events.contract_id
                            WHERE contracts.message_id = message.message_id), '')
              ) < ?
            ORDER BY received_at
            """,
            (cutoff,),
        ).fetchall()
        return [row[0] for row in rows]

    def delete_message(self, message_id: str) -> None:
        with self.connection:
            self.connection.execute(
                "DELETE FROM sent_events WHERE contract_id IN (SELECT id FROM contracts WHERE message_id = ?)",
                (message_id,),
            )
            self.connection.execute("DELETE FROM contracts WHERE message_id = ?", (message_id,))
            self.connection.execute("DELETE FROM messages WHERE message_id = ?", (message_id,))


def to_contract(row: tuple[Any, ...]) -> StoredContract:
    contract_id, message_id, sender_address, subject, extracted_json, decision, reasons_json, status, *delivery = row
    return StoredContract(
        contract_id, message_id, sender_address, subject, extracted_json, decision, json.loads(reasons_json), status,
        *delivery,
    )
