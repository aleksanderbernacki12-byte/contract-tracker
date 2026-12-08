import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from contract_tracker.mailbot.bot import Bot
from contract_tracker.mailbot.health import Health, HealthState, combined, health_path
from tests.mailbot.test_bot import make_bot

START = datetime(2026, 12, 8, 6, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self) -> None:
        self.current = START

    def __call__(self) -> datetime:
        return self.current


def make_health(tmp_path: Path, clock: Clock | None = None) -> tuple[Health, list[tuple[str, str]]]:
    sent: list[tuple[str, str]] = []
    health = Health(tmp_path / "db.sqlite3.health.json", lambda title, body: sent.append((title, body)),
                    threshold=3, now=clock or Clock())
    return health, sent


def test_health_file_sits_next_to_the_database() -> None:
    assert health_path(Path("/x/mailbot.sqlite3")) == Path("/x/mailbot.sqlite3.health.json")


def test_alerts_once_when_failures_reach_the_threshold(tmp_path: Path) -> None:
    health, sent = make_health(tmp_path)
    health.failure(RuntimeError("keychain entry missing"))
    health.failure(RuntimeError("keychain entry missing"))
    assert sent == []
    health.failure(RuntimeError("keychain entry missing"))
    health.failure(RuntimeError("keychain entry missing"))
    [(title, body)] = sent
    assert title == "Avtalsboten fungerar inte"
    assert "3 körningar i rad" in body and "RuntimeError: keychain entry missing" in body


def test_count_survives_restarts(tmp_path: Path) -> None:
    # launchd restarts the process after every crashed start; a fresh Health must continue the count.
    for _ in range(3):
        health, sent = make_health(tmp_path)
        health.failure("start failed")
    assert len(sent) == 1


def test_repeats_the_alert_while_still_failing(tmp_path: Path) -> None:
    clock = Clock()
    health, sent = make_health(tmp_path, clock)
    for _ in range(3):
        health.failure("down")
    clock.current += timedelta(hours=5)
    health.failure("down")
    assert len(sent) == 1
    clock.current += timedelta(hours=1)
    health.failure("down")
    assert len(sent) == 2


def test_recovery_after_an_alert_is_reported_and_resets(tmp_path: Path) -> None:
    health, sent = make_health(tmp_path)
    for _ in range(3):
        health.failure("down")
    health.success()
    assert [title for title, _ in sent] == ["Avtalsboten fungerar inte", "Avtalsboten fungerar igen"]
    assert health.load() == HealthState()


def test_recovery_before_any_alert_is_silent(tmp_path: Path) -> None:
    health, sent = make_health(tmp_path)
    health.failure("blip")
    health.success()
    assert sent == []
    assert health.load() == HealthState()


def test_a_failing_alert_channel_does_not_raise(tmp_path: Path) -> None:
    def broken(title: str, body: str) -> None:
        raise OSError("smtp down")

    health = Health(tmp_path / "h.json", broken, threshold=1, now=Clock())
    health.failure("down")
    assert health.load().alerted_at is not None


def test_combined_alert_tries_every_channel(tmp_path: Path) -> None:
    reached: list[str] = []

    def broken(title: str, body: str) -> None:
        raise OSError("smtp down")

    combined(broken, lambda title, body: reached.append(title))("t", "b")
    assert reached == ["t"]


def test_an_unreadable_health_file_starts_over(tmp_path: Path) -> None:
    health, _ = make_health(tmp_path)
    health.path.write_text("{not json")
    health.failure("down")
    assert health.load().consecutive_failures == 1


class StopLoop(Exception):
    pass


def run_polls(bot: Bot, health: Health, polls: int, monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    def sleep(_: float) -> None:
        nonlocal calls
        calls += 1
        if calls >= polls:
            raise StopLoop

    monkeypatch.setattr(time, "sleep", sleep)
    with pytest.raises(StopLoop):
        bot.run_forever(health)


def test_a_failing_poll_no_longer_kills_the_loop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bot, _ = make_bot(tmp_path)
    health, sent = make_health(tmp_path)

    def broken_poll() -> None:
        raise ConnectionError("imap down")

    monkeypatch.setattr(bot, "run_once", broken_poll)
    run_polls(bot, health, 3, monkeypatch)
    assert health.load().consecutive_failures == 3
    assert len(sent) == 1 and "ConnectionError: imap down" in sent[0][1]


def test_a_good_poll_resets_the_count(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bot, _ = make_bot(tmp_path)
    health, _ = make_health(tmp_path)
    health.failure("earlier")
    run_polls(bot, health, 1, monkeypatch)
    assert health.load() == HealthState()
