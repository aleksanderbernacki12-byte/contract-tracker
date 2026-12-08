"""MCP server that lets an agent read the contract tracker, never act on it.

Scope, on purpose:
- Read-only. The database is opened with SQLite's mode=ro, so no tool can change a contract even by mistake.
- Nothing irreversible. Approving a contract and sending mail stay with a person (`mailbot approve`).
- Audited. Every call, allowed or refused, is appended to logs/mcp-audit.jsonl.
- Kill switch. Creating the file `mcp.disabled` next to mailbot.toml, or setting CONTRACT_TRACKER_MCP_DISABLED=1,
  makes every tool refuse at once, without restarting the agent.

Run with: .venv/bin/python -m contract_tracker.mcp_server --config mailbot.toml
"""

import argparse
import functools
import json
import os
import sqlite3
import time
from collections.abc import Callable
from dataclasses import asdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, ParamSpec, TypeVar

from pydantic import ValidationError

from contract_tracker.date_engine import calendar_events
from contract_tracker.mailbot.config import load_config
from contract_tracker.mailbot.health import health_path
from contract_tracker.mailbot.operator import reply_due
from contract_tracker.mailbot.store import CONTRACT_COLUMNS, StoredContract, to_contract
from contract_tracker.models import ContractTerms
from contract_tracker.review_gate import plausibility_problems
from contract_tracker.usage_log import read_usage, summarize

KILL_SWITCH_ENV = "CONTRACT_TRACKER_MCP_DISABLED"
KILL_SWITCH_FILE = "mcp.disabled"
AUDIT_LOG = Path("logs") / "mcp-audit.jsonl"
STALE_AFTER_POLLS = 3

P = ParamSpec("P")
R = TypeVar("R")


class ToolRefused(Exception):
    pass


class Tracker:
    """Everything the tools may touch, resolved once from mailbot.toml."""

    def __init__(self, root: Path, database_path: Path, poll_interval_seconds: int, usage_log: Path) -> None:
        self.root = root
        self.database_path = database_path
        self.poll_interval_seconds = poll_interval_seconds
        self.usage_log = usage_log
        self.audit_log = root / AUDIT_LOG

    @classmethod
    def from_config(cls, config_path: Path) -> "Tracker":
        config = load_config(config_path)
        root = config_path.resolve().parent
        configured = os.environ.get("CONTRACT_TRACKER_USAGE_LOG")
        usage = Path(configured) if configured else root / "logs" / "usage.jsonl"
        return cls(root, config.database_path.resolve(), config.poll_interval_seconds, usage)

    # --- guard -------------------------------------------------------------------------------------------------

    def disabled(self) -> bool:
        return os.environ.get(KILL_SWITCH_ENV, "") not in ("", "0") or (self.root / KILL_SWITCH_FILE).exists()

    def audit(self, tool: str, arguments: dict[str, Any], ok: bool, error: str | None, started: float) -> None:
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tool": tool,
            "arguments": json.dumps(arguments, default=str, ensure_ascii=False)[:500],
            "ok": ok,
            "error": error,
            "duration_ms": round((time.monotonic() - started) * 1000),
        }
        try:
            self.audit_log.parent.mkdir(parents=True, exist_ok=True)
            with self.audit_log.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            pass  # An audit write must not turn a read into an error; the tool result still reaches the agent.

    def guarded(self, tool: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(tool)
        def run(*args: P.args, **kwargs: P.kwargs) -> R:
            started = time.monotonic()
            if self.disabled():
                self.audit(tool.__name__, dict(kwargs), False, "disabled by kill switch", started)
                raise ToolRefused(
                    f"The contract-tracker tools are switched off by the operator ({KILL_SWITCH_FILE} or {KILL_SWITCH_ENV})."
                )
            try:
                result = tool(*args, **kwargs)
            except Exception as error:
                self.audit(tool.__name__, dict(kwargs), False, f"{type(error).__name__}: {error}"[:300], started)
                raise
            self.audit(tool.__name__, dict(kwargs), True, None, started)
            return result
        return run

    # --- read-only data access -----------------------------------------------------------------------------------

    def connect(self) -> sqlite3.Connection:
        if not self.database_path.exists():
            raise FileNotFoundError(f"no database at {self.database_path}; the bot has not run yet")
        return sqlite3.connect(f"{self.database_path.as_uri()}?mode=ro", uri=True)

    def contracts(self, where: str = "", parameters: tuple[Any, ...] = ()) -> list[StoredContract]:
        with self.connect() as connection:
            rows = connection.execute(f"SELECT {CONTRACT_COLUMNS} FROM contracts {where} ORDER BY id", parameters)
            return [to_contract(row) for row in rows.fetchall()]

    # --- tools -------------------------------------------------------------------------------------------------

    def review_queue(self) -> list[dict[str, Any]]:
        """Contracts the bot held for a person, oldest first, with why and when the customer must have an answer."""
        return [
            {
                "id": f"ct-{contract.id}",
                "sender": contract.sender_address,
                "subject": contract.subject,
                "received": contract.created_at,
                "reply_by": reply_due(contract.created_at).isoformat(),
                "reasons": contract.reasons,
            }
            for contract in self.contracts("WHERE status = 'awaiting_review'")
        ]

    def contract(self, contract_id: str) -> dict[str, Any]:
        """One contract: what the model extracted, the review decision, and what was planned or delivered."""
        number = parse_contract_id(contract_id)
        found = self.contracts("WHERE id = ?", (number,))
        if not found:
            raise ValueError(f"no contract ct-{number}")
        contract = found[0]
        return {
            "id": f"ct-{contract.id}",
            "status": contract.status,
            "decision": contract.decision,
            "reasons": contract.reasons,
            "sender": contract.sender_address,
            "subject": contract.subject,
            "received": contract.created_at,
            "extracted": json.loads(contract.extracted_json),
            "approved_overrides": json.loads(contract.overrides_json) if contract.overrides_json else None,
            "planned_events": json.loads(contract.planned_events_json) if contract.planned_events_json else None,
            "delivered_at": contract.delivered_at,
        }

    def compute_deadlines(self, terms: dict[str, Any], today: str | None = None) -> dict[str, Any]:
        """Runs the deterministic date engine on contract terms. No model is involved: same input, same dates."""
        reference = date.fromisoformat(today) if today else date.today()
        try:
            validated = ContractTerms.model_validate(terms)
        except ValidationError as error:
            return {"valid": False, "problems": [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]}
        events = calendar_events(validated, reference)
        return {
            "valid": True,
            "today": reference.isoformat(),
            "problems": plausibility_problems(validated, reference),
            "events": [
                {"date": event.date.isoformat(), "kind": event.kind, "title": event.title, "period": event.period}
                for event in events
            ],
        }

    def bot_health(self) -> dict[str, Any]:
        """Whether the polling loop is alive and how many runs in a row have failed."""
        lock = Path(f"{self.database_path}.lock")
        last_poll = datetime.fromtimestamp(lock.stat().st_mtime, timezone.utc) if lock.exists() else None
        seconds_since = (datetime.now(timezone.utc) - last_poll).total_seconds() if last_poll else None
        health_file = health_path(self.database_path)
        state = json.loads(health_file.read_text(encoding="utf-8")) if health_file.exists() else None
        return {
            "last_poll": last_poll.isoformat(timespec="seconds") if last_poll else None,
            "seconds_since_last_poll": round(seconds_since) if seconds_since is not None else None,
            "stale": seconds_since is None or seconds_since > STALE_AFTER_POLLS * self.poll_interval_seconds,
            "consecutive_failures": state["consecutive_failures"] if state else 0,
            "last_error": state.get("last_error") if state else None,
            "alerted_at": state.get("alerted_at") if state else None,
        }

    def usage_summary(self) -> list[dict[str, Any]]:
        """Model calls per document type: count, failures, total and median cost, median tokens and seconds."""
        return [asdict(summary) for summary in summarize(read_usage(self.usage_log))]


def parse_contract_id(contract_id: str) -> int:
    text = str(contract_id).strip().lower().removeprefix("ct-")
    if not text.isdigit():
        raise ValueError(f"contract id must look like ct-12 or 12, got {contract_id!r}")
    return int(text)


TOOL_NAMES = ("review_queue", "contract", "compute_deadlines", "bot_health", "usage_summary")


def build_server(tracker: Tracker) -> Any:
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.types import ToolAnnotations

    def explained(tool: Callable[..., Any]) -> Callable[..., Any]:
        # Refusals and bad input are expected: the agent should read why (kill switch, unknown contract) instead of
        # the SDK's bare "Error executing tool".
        @functools.wraps(tool)
        def run(*args: Any, **kwargs: Any) -> Any:
            try:
                return tool(*args, **kwargs)
            except (ToolRefused, ValueError, FileNotFoundError) as error:
                raise ToolError(str(error)) from error
        return run

    server = MCPServer(
        "contract-tracker",
        instructions=(
            "Read-only view of the Forwardly contract tracker. You can see the review queue, single contracts, "
            "bot health and model spend, and compute deadlines with the deterministic date engine. You cannot "
            "approve contracts or send mail: tell the operator what to approve instead."
        ),
    )
    read_only = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
    for name in TOOL_NAMES:
        method = getattr(tracker, name)
        server.add_tool(explained(tracker.guarded(method)), name=name, description=method.__doc__, annotations=read_only)
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m contract_tracker.mcp_server")
    parser.add_argument("--config", type=Path, default=Path("mailbot.toml"))
    arguments = parser.parse_args(argv)
    build_server(Tracker.from_config(arguments.config)).run("stdio")


if __name__ == "__main__":
    main()
