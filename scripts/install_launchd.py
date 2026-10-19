"""Writes the mailbot and purge plists to ~/Library/LaunchAgents and loads them."""
import plistlib
import shutil
import subprocess
from pathlib import Path
from typing import Any

LABEL = "se.studioaleco.contract-tracker.mailbot"
PURGE_LABEL = "se.studioaleco.contract-tracker.purge"


def load(label: str, plist: dict[str, Any]) -> None:
    target = Path.home() / "Library/LaunchAgents" / f"{label}.plist"
    target.write_bytes(plistlib.dumps({"Label": label, **plist}))
    domain = f"gui/{subprocess.check_output(['id', '-u'], text=True).strip()}"
    subprocess.run(["launchctl", "bootout", domain, str(target)], check=False, capture_output=True)
    subprocess.run(["launchctl", "bootstrap", domain, str(target)], check=True)
    print(f"Loaded {target}")


def main() -> None:
    repository = Path(__file__).resolve().parent.parent
    claude = shutil.which("claude")
    if claude is None:
        raise SystemExit("claude is not on PATH; launchd needs its directory")
    logs = repository / "logs"
    logs.mkdir(exist_ok=True)
    mailbot = [str(repository / ".venv/bin/python"), "-m", "contract_tracker.mailbot"]
    load(LABEL, {
        "ProgramArguments": [*mailbot, "run"],
        "WorkingDirectory": str(repository),
        # launchd starts with a bare PATH; claude -p must be findable.
        "EnvironmentVariables": {"PATH": f"{Path(claude).parent}:/usr/bin:/bin", "PYTHONUNBUFFERED": "1"},
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(logs / "mailbot.log"),
        "StandardErrorPath": str(logs / "mailbot.err.log"),
    })
    # The privacy pages promise deletion 30 days after the reply; a daily run keeps that promise without anyone
    # remembering it. launchd runs a missed calendar job when the Mac wakes.
    load(PURGE_LABEL, {
        "ProgramArguments": [*mailbot, "purge", "--confirm"],
        "WorkingDirectory": str(repository),
        "EnvironmentVariables": {"PYTHONUNBUFFERED": "1"},
        "StartCalendarInterval": {"Hour": 3, "Minute": 30},
        "StandardOutPath": str(logs / "purge.log"),
        "StandardErrorPath": str(logs / "purge.err.log"),
    })


if __name__ == "__main__":
    main()
