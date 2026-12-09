import asyncio
import json
import sqlite3
from pathlib import Path
from typing import Any

import pytest

from contract_tracker.mailbot.store import Store
from contract_tracker.mcp_server import (
    KILL_SWITCH_ENV,
    KILL_SWITCH_FILE,
    TOOL_NAMES,
    ToolRefused,
    Tracker,
    build_server,
    parse_contract_id,
)
from contract_tracker.usage_log import UsageRecord, write_usage

TERMS: dict[str, Any] = {
    "counterparty_name": "Städbolaget Glans AB",
    "effective_date": "2026-01-01",
    "initial_term_months": 36,
    "notice_period": {"value": 3, "unit": "months"},
    "auto_renews": True,
    "renewal_term_months": 12,
    "termination_clause_quote": "Q",
    "financial_milestones": [],
    "extension_option": None,
    "open_ended": False,
    "extraction_confidence": 0.95,
}


def make_tracker(tmp_path: Path) -> Tracker:
    database = tmp_path / "mailbot.sqlite3"
    store = Store(database)
    extracted = json.dumps({**TERMS, "ambiguities": [], "notes": []})
    store.record_attempt("<m1>", "anna@kund.se", "Avtal 1")
    store.save_contract("<m1>", "anna@kund.se", "Avtal 1", extracted, "needs_review", ["counterparty unclear"],
                        "awaiting_review")
    store.record_attempt("<m2>", "anna@kund.se", "Avtal 2")
    store.save_contract("<m2>", "anna@kund.se", "Avtal 2", extracted, "ok", [], "sent")
    return Tracker(tmp_path, database, 60, tmp_path / "logs" / "usage.jsonl")


def audit_entries(tracker: Tracker) -> list[dict[str, Any]]:
    return [json.loads(line) for line in tracker.audit_log.read_text().splitlines()]


def test_review_queue_lists_only_held_contracts(tmp_path: Path) -> None:
    [held] = make_tracker(tmp_path).review_queue()
    assert held["id"] == "ct-1" and held["reasons"] == ["counterparty unclear"]
    assert held["reply_by"]


def test_contract_details_and_id_forms(tmp_path: Path) -> None:
    tracker = make_tracker(tmp_path)
    details = tracker.contract("ct-2")
    assert details["status"] == "sent" and details["extracted"]["counterparty_name"] == "Städbolaget Glans AB"
    assert tracker.contract("2")["id"] == "ct-2"
    with pytest.raises(ValueError, match="no contract ct-9"):
        tracker.contract("ct-9")
    with pytest.raises(ValueError):
        parse_contract_id("drop table")


def test_the_database_cannot_be_written_through_the_tools(tmp_path: Path) -> None:
    tracker = make_tracker(tmp_path)
    with tracker.connect() as connection, pytest.raises(sqlite3.OperationalError, match="readonly"):
        connection.execute("DELETE FROM contracts")


def test_compute_deadlines_is_deterministic_and_rejects_bad_terms(tmp_path: Path) -> None:
    tracker = make_tracker(tmp_path)
    first = tracker.compute_deadlines(TERMS, today="2026-12-08")
    assert first == tracker.compute_deadlines(TERMS, today="2026-12-08")
    assert first["valid"] and any(event["kind"] == "deadline" for event in first["events"])
    broken = tracker.compute_deadlines({**TERMS, "notice_period": None}, today="2026-12-08")
    assert not broken["valid"] and broken["problems"]


def test_bot_health_reports_failures_and_staleness(tmp_path: Path) -> None:
    tracker = make_tracker(tmp_path)
    assert tracker.bot_health()["stale"]  # no poll yet
    Path(f"{tracker.database_path}.lock").touch()
    (tmp_path / "mailbot.sqlite3.health.json").write_text(json.dumps(
        {"consecutive_failures": 4, "first_failure_at": "x", "last_error": "imap down", "alerted_at": None}))
    health = tracker.bot_health()
    assert not health["stale"] and health["consecutive_failures"] == 4 and health["last_error"] == "imap down"


def test_usage_summary_reads_the_cost_log(tmp_path: Path) -> None:
    tracker = make_tracker(tmp_path)
    write_usage(UsageRecord(timestamp="t", harness="cli", schema="ExtractedTerms", model="m", ok=True,
                            cost_usd=0.0555), tracker.usage_log)
    [summary] = tracker.usage_summary()
    assert summary["key"] == "cli/ExtractedTerms" and summary["total_cost_usd"] == 0.0555


def test_kill_switch_refuses_every_tool_and_is_audited(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tracker = make_tracker(tmp_path)
    (tmp_path / KILL_SWITCH_FILE).touch()
    with pytest.raises(ToolRefused):
        tracker.guarded(tracker.review_queue)()
    (tmp_path / KILL_SWITCH_FILE).unlink()
    monkeypatch.setenv(KILL_SWITCH_ENV, "1")
    with pytest.raises(ToolRefused):
        tracker.guarded(tracker.bot_health)()
    assert [(e["tool"], e["ok"], e["error"]) for e in audit_entries(tracker)] == [
        ("review_queue", False, "disabled by kill switch"), ("bot_health", False, "disabled by kill switch")]


def test_every_call_is_audited_with_its_outcome(tmp_path: Path) -> None:
    tracker = make_tracker(tmp_path)
    tracker.guarded(tracker.contract)(contract_id="ct-1")
    with pytest.raises(ValueError):
        tracker.guarded(tracker.contract)(contract_id="ct-9")
    ok, failed = audit_entries(tracker)
    assert ok["tool"] == "contract" and ok["ok"] and "ct-1" in ok["arguments"]
    assert not failed["ok"] and "no contract ct-9" in failed["error"]


def test_server_exposes_only_read_only_tools(tmp_path: Path) -> None:
    server = build_server(make_tracker(tmp_path))
    tools = asyncio.run(server.list_tools())
    assert sorted(tool.name for tool in tools) == sorted(TOOL_NAMES)
    assert all(tool.annotations.read_only_hint and not tool.annotations.destructive_hint for tool in tools)
    assert not any(word in tool.name for tool in tools for word in ("approve", "send", "delete", "purge"))


def test_a_tool_call_through_mcp_returns_the_queue(tmp_path: Path) -> None:
    server = build_server(make_tracker(tmp_path))
    result = asyncio.run(server.call_tool("review_queue", {}))
    text = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "ct-1" in text and "counterparty unclear" in text


def test_the_agent_is_told_why_a_call_was_refused(tmp_path: Path) -> None:
    from mcp.server.mcpserver.exceptions import ToolError

    tracker = make_tracker(tmp_path)
    server = build_server(tracker)
    (tmp_path / KILL_SWITCH_FILE).touch()
    with pytest.raises(ToolError, match="switched off by the operator"):
        asyncio.run(server.call_tool("review_queue", {}))
    (tmp_path / KILL_SWITCH_FILE).unlink()
    with pytest.raises(ToolError, match="no contract ct-9"):
        asyncio.run(server.call_tool("contract", {"contract_id": "ct-9"}))


def test_search_contracts_returns_clauses_from_the_read_only_index(tmp_path: Path) -> None:
    from contract_tracker.rag.index import build_index
    from tests.rag.helpers import ELEVATOR

    folder = tmp_path / "avtal"
    folder.mkdir()
    (folder / "hiss.txt").write_text(ELEVATOR, encoding="utf-8")
    build_index(tmp_path / "rag.sqlite3", [folder], None)
    tracker = make_tracker(tmp_path)
    before = (tmp_path / "rag.sqlite3").read_bytes()

    found = tracker.guarded(tracker.search_contracts)(query="försäkringsbelopp hiss", k=2)

    assert found["search"] == "lexical"
    assert found["note"]  # the agent learns that only keyword search ran
    assert "10 000 000 kr" in found["results"][0]["text"]
    assert found["results"][0]["contract"] == "SERVICEAVTAL – HISSAR"
    assert (tmp_path / "rag.sqlite3").read_bytes() == before
    assert audit_entries(tracker)[-1]["tool"] == "search_contracts"
    with pytest.raises(ValueError):
        tracker.search_contracts(query="  ")


def test_search_contracts_explains_a_missing_index(tmp_path: Path) -> None:
    tracker = make_tracker(tmp_path)
    with pytest.raises(FileNotFoundError, match="contract_tracker.rag index"):
        tracker.search_contracts(query="garanti")
