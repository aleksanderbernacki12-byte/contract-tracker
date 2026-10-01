import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

GMAIL_KEYCHAIN_SERVICE = "contract-tracker-gmail"
ANTHROPIC_KEYCHAIN_SERVICE = "contract-tracker-anthropic"


@dataclass(frozen=True)
class MailbotConfig:
    bot_address: str
    operator_address: str
    allowed_senders: tuple[str, ...]
    extractor: Literal["cli", "api"]
    database_path: Path
    poll_interval_seconds: int


def load_config(path: Path) -> MailbotConfig:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    extractor = raw["extractor"]
    if extractor not in ("cli", "api"):
        raise ValueError(f"extractor must be 'cli' or 'api', got {extractor!r}")
    return MailbotConfig(
        bot_address=raw["bot_address"],
        operator_address=raw["operator_address"],
        allowed_senders=tuple(raw["allowed_senders"]),
        extractor=extractor,
        # Relative to the config file so launchd's working directory does not matter.
        database_path=path.parent / raw["database_path"],
        poll_interval_seconds=int(raw["poll_interval_seconds"]),
    )


def keychain_secret(service: str, account: str) -> str:
    completed = subprocess.run(
        ["security", "find-generic-password", "-s", service, "-a", account, "-w"],
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


def is_allowed(address: str, allowed_senders: tuple[str, ...]) -> bool:
    address = address.strip().lower()
    domain = "@" + address.rpartition("@")[2]
    return any(entry.lower() in (address, domain) for entry in allowed_senders)
