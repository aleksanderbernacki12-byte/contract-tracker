"""Cost and token usage per model call, appended to a JSONL file.

Every call through the Claude Code CLI or the API writes one line, whether it succeeded or not, so spend can be
followed per document type. Logging must never break an extraction: a write error is reported on stderr and ignored.
"""

import argparse
import json
import os
import statistics
import sys
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

USAGE_LOG_ENV = "CONTRACT_TRACKER_USAGE_LOG"
DEFAULT_USAGE_LOG = Path("logs") / "usage.jsonl"

Harness = Literal["cli", "api"]


@dataclass(frozen=True)
class UsageRecord:
    timestamp: str
    harness: Harness
    schema: str
    model: str | None
    ok: bool
    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_creation_input_tokens: int | None = None
    cache_read_input_tokens: int | None = None
    # The CLI reports what the call would cost at API prices. The API reports tokens only; we do not keep a price
    # table here, because prices change and a stale table would be worse than no number.
    cost_usd: float | None = None
    duration_ms: int | None = None
    error: str | None = None


def usage_log_path() -> Path:
    configured = os.environ.get(USAGE_LOG_ENV)
    return Path(configured) if configured else DEFAULT_USAGE_LOG


def now_utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _int(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _float(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    return float(value) if isinstance(value, (int, float)) else None


def _model_from_cli(result: Mapping[str, Any], fallback: str | None) -> str | None:
    model_usage = result.get("modelUsage")
    if isinstance(model_usage, Mapping) and model_usage:
        return ",".join(sorted(str(name) for name in model_usage))
    return fallback


def record_from_cli_result(
    result: Mapping[str, Any], schema: str, model: str | None, ok: bool, error: str | None = None
) -> UsageRecord:
    usage = result.get("usage")
    tokens: Mapping[str, Any] = usage if isinstance(usage, Mapping) else {}
    return UsageRecord(
        timestamp=now_utc(),
        harness="cli",
        schema=schema,
        model=_model_from_cli(result, model),
        ok=ok,
        input_tokens=_int(tokens.get("input_tokens")),
        output_tokens=_int(tokens.get("output_tokens")),
        cache_creation_input_tokens=_int(tokens.get("cache_creation_input_tokens")),
        cache_read_input_tokens=_int(tokens.get("cache_read_input_tokens")),
        cost_usd=_float(result.get("total_cost_usd")),
        duration_ms=_int(result.get("duration_ms")),
        error=error,
    )


def record_from_api_usage(
    usage: object, schema: str, model: str, duration_ms: int, ok: bool, error: str | None = None
) -> UsageRecord:
    return UsageRecord(
        timestamp=now_utc(),
        harness="api",
        schema=schema,
        model=model,
        ok=ok,
        input_tokens=_int(getattr(usage, "input_tokens", None)),
        output_tokens=_int(getattr(usage, "output_tokens", None)),
        cache_creation_input_tokens=_int(getattr(usage, "cache_creation_input_tokens", None)),
        cache_read_input_tokens=_int(getattr(usage, "cache_read_input_tokens", None)),
        duration_ms=duration_ms,
        error=error,
    )


def record_failure(harness: Harness, schema: str, model: str | None, error: str, duration_ms: int) -> UsageRecord:
    return UsageRecord(
        timestamp=now_utc(), harness=harness, schema=schema, model=model, ok=False,
        duration_ms=duration_ms, error=error[:300],
    )


def write_usage(record: UsageRecord, path: Path | None = None) -> None:
    target = path or usage_log_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")
    except OSError as error:
        print(f"usage log: could not write {target}: {error}", file=sys.stderr)


def read_usage(path: Path) -> list[UsageRecord]:
    records: list[UsageRecord] = []
    if not path.exists():
        return records
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            records.append(UsageRecord(**json.loads(line)))
        except (json.JSONDecodeError, TypeError) as error:
            print(f"usage log: skipping line {number}: {error}", file=sys.stderr)
    return records


@dataclass(frozen=True)
class Summary:
    key: str
    calls: int
    failures: int
    total_cost_usd: float | None
    median_cost_usd: float | None
    median_input_tokens: int | None
    median_output_tokens: int | None
    median_duration_s: float | None


def _median(values: Iterable[float]) -> float | None:
    collected = list(values)
    return statistics.median(collected) if collected else None


def summarize(records: Iterable[UsageRecord]) -> list[Summary]:
    groups: dict[str, list[UsageRecord]] = {}
    for record in records:
        groups.setdefault(f"{record.harness}/{record.schema}", []).append(record)
    summaries = []
    for key in sorted(groups):
        group = groups[key]
        costs = [r.cost_usd for r in group if r.cost_usd is not None]
        inputs = [r.input_tokens for r in group if r.input_tokens is not None]
        outputs = [r.output_tokens for r in group if r.output_tokens is not None]
        durations = [r.duration_ms / 1000 for r in group if r.duration_ms is not None]
        median_input = _median(inputs)
        median_output = _median(outputs)
        summaries.append(Summary(
            key=key,
            calls=len(group),
            failures=sum(1 for r in group if not r.ok),
            total_cost_usd=round(sum(costs), 4) if costs else None,
            median_cost_usd=_median(costs),
            median_input_tokens=round(median_input) if median_input is not None else None,
            median_output_tokens=round(median_output) if median_output is not None else None,
            median_duration_s=_median(durations),
        ))
    return summaries


def _fmt(value: float | int | None, pattern: str) -> str:
    return "–" if value is None else format(value, pattern)


def render(summaries: list[Summary]) -> str:
    if not summaries:
        return "No calls logged yet."
    header = f"{'harness/schema':<28}{'calls':>6}{'fail':>6}{'total $':>10}{'median $':>10}{'in tok':>9}{'out tok':>9}{'sec':>7}"
    rows = [
        f"{s.key:<28}{s.calls:>6}{s.failures:>6}{_fmt(s.total_cost_usd, '.4f'):>10}{_fmt(s.median_cost_usd, '.4f'):>10}"
        f"{_fmt(s.median_input_tokens, 'd'):>9}{_fmt(s.median_output_tokens, 'd'):>9}{_fmt(s.median_duration_s, '.1f'):>7}"
        for s in summaries
    ]
    return "\n".join([header, *rows, "Costs come from the CLI only; API calls log tokens."])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize model cost and token usage per document type.")
    parser.add_argument("--path", type=Path, default=None, help=f"usage log (default ${USAGE_LOG_ENV} or {DEFAULT_USAGE_LOG})")
    args = parser.parse_args(argv)
    print(render(summarize(read_usage(args.path or usage_log_path()))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
