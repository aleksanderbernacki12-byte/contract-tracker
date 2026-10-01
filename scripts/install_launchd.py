"""Writes ~/Library/LaunchAgents/se.studioaleco.contract-tracker.mailbot.plist and loads it."""
import plistlib
import shutil
import subprocess
from pathlib import Path

LABEL = "se.studioaleco.contract-tracker.mailbot"


def main() -> None:
    repository = Path(__file__).resolve().parent.parent
    claude = shutil.which("claude")
    if claude is None:
        raise SystemExit("claude is not on PATH; launchd needs its directory")
    logs = repository / "logs"
    logs.mkdir(exist_ok=True)
    plist = {
        "Label": LABEL,
        "ProgramArguments": [str(repository / ".venv/bin/python"), "-m", "contract_tracker.mailbot", "run"],
        "WorkingDirectory": str(repository),
        # launchd starts with a bare PATH; claude -p must be findable.
        "EnvironmentVariables": {"PATH": f"{Path(claude).parent}:/usr/bin:/bin", "PYTHONUNBUFFERED": "1"},
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": str(logs / "mailbot.log"),
        "StandardErrorPath": str(logs / "mailbot.err.log"),
    }
    target = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
    target.write_bytes(plistlib.dumps(plist))
    domain = f"gui/{subprocess.check_output(['id', '-u'], text=True).strip()}"
    subprocess.run(["launchctl", "bootout", domain, str(target)], check=False, capture_output=True)
    subprocess.run(["launchctl", "bootstrap", domain, str(target)], check=True)
    print(f"Loaded {target}")


if __name__ == "__main__":
    main()
