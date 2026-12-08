from pathlib import Path

import pytest

from contract_tracker.usage_log import USAGE_LOG_ENV


@pytest.fixture(autouse=True)
def isolated_usage_log(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    # Keep test runs out of the real usage log.
    path = tmp_path / "usage.jsonl"
    monkeypatch.setenv(USAGE_LOG_ENV, str(path))
    return path
