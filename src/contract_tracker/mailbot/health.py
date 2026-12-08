"""Tells the operator when the polling loop keeps failing, and when it recovers.

Without this the bot failed silently: launchd restarted it on every crash, so a missing Keychain entry turned into
some 25,000 failed starts that nobody saw. The state lives in a file so the count survives those restarts.
"""

import json
import logging
import subprocess
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

ALERT_AFTER_FAILURES = 5
REPEAT_ALERT_EVERY = timedelta(hours=6)

logger = logging.getLogger(__name__)

Alert = Callable[[str, str], None]


@dataclass
class HealthState:
    consecutive_failures: int = 0
    first_failure_at: str | None = None
    last_error: str | None = None
    alerted_at: str | None = None


def health_path(database_path: Path) -> Path:
    return database_path.with_name(database_path.name + ".health.json")


def describe(error: BaseException | str) -> str:
    text = error if isinstance(error, str) else f"{type(error).__name__}: {error}"
    return text.strip().splitlines()[-1][:300] if text.strip() else "unknown error"


class Health:
    def __init__(
        self,
        path: Path,
        alert: Alert,
        threshold: int = ALERT_AFTER_FAILURES,
        repeat_every: timedelta = REPEAT_ALERT_EVERY,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self.path = path
        self.alert = alert
        self.threshold = threshold
        self.repeat_every = repeat_every
        self.now = now

    def load(self) -> HealthState:
        try:
            return HealthState(**json.loads(self.path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            return HealthState()
        except (OSError, ValueError, TypeError) as error:
            logger.warning("health file %s unreadable, starting over: %s", self.path, error)
            return HealthState()

    def save(self, state: HealthState) -> None:
        try:
            self.path.write_text(json.dumps(asdict(state)), encoding="utf-8")
        except OSError as error:
            logger.warning("could not write health file %s: %s", self.path, error)

    def failure(self, error: BaseException | str) -> None:
        state = self.load()
        now = self.now()
        state.consecutive_failures += 1
        state.first_failure_at = state.first_failure_at or now.isoformat(timespec="seconds")
        state.last_error = describe(error)
        if state.consecutive_failures >= self.threshold and self._alert_due(state, now):
            self._send(
                "Avtalsboten fungerar inte",
                f"{state.consecutive_failures} körningar i rad har misslyckats sedan {state.first_failure_at}.\n"
                f"Senaste fel: {state.last_error}\n\n"
                "Inga avtal besvaras förrän felet är åtgärdat. Se logs/mailbot.err.log.",
            )
            state.alerted_at = now.isoformat(timespec="seconds")
        self.save(state)

    def success(self) -> None:
        state = self.load()
        if state.consecutive_failures == 0:
            return
        if state.alerted_at is not None:
            self._send(
                "Avtalsboten fungerar igen",
                f"Boten kör igen efter {state.consecutive_failures} misslyckade körningar sedan "
                f"{state.first_failure_at}.\nSenaste fel var: {state.last_error}",
            )
        self.save(HealthState())

    def _alert_due(self, state: HealthState, now: datetime) -> bool:
        if state.alerted_at is None:
            return True
        return now - datetime.fromisoformat(state.alerted_at) >= self.repeat_every

    def _send(self, title: str, body: str) -> None:
        # An alert that fails must not hide the failure it reports, or crash the loop.
        try:
            self.alert(title, body)
        except Exception:
            logger.exception("could not send health alert %r", title)


def notify_mac(title: str, body: str) -> None:
    # A local notification needs no network or password, so it works when exactly those are what broke.
    if sys.platform != "darwin":
        return
    script = f"display notification {json.dumps(body.splitlines()[0])} with title {json.dumps(title)}"
    subprocess.run(["osascript", "-e", script], check=False, capture_output=True, timeout=10)


def combined(*alerts: Alert) -> Alert:
    def alert(title: str, body: str) -> None:
        for each in alerts:
            try:
                each(title, body)
            except Exception:
                logger.exception("health alert channel failed")
    return alert
