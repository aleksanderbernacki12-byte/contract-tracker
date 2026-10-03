import csv
from decimal import Decimal
from pathlib import Path
from typing import Protocol

INDEX_DIRECTORY = Path(__file__).resolve().parents[3] / "data" / "index"


class IndexSource(Protocol):
    def value(self, series: str, year: int, month: int) -> Decimal | None: ...

    def has_series(self, series: str) -> bool: ...


class LocalIndexTable:
    """Published index values stored as data/index/<series>.csv with columns year,month,value."""

    def __init__(self, directory: Path = INDEX_DIRECTORY) -> None:
        self.directory = directory
        self.tables: dict[str, dict[tuple[int, int], Decimal]] = {}

    def value(self, series: str, year: int, month: int) -> Decimal | None:
        if series not in self.tables:
            self.tables[series] = self.load(series)
        return self.tables[series].get((year, month))

    def has_series(self, series: str) -> bool:
        if series not in self.tables:
            self.tables[series] = self.load(series)
        return bool(self.tables[series])

    def load(self, series: str) -> dict[tuple[int, int], Decimal]:
        path = self.directory / f"{series}.csv"
        if not path.exists():
            return {}
        with path.open(encoding="utf-8", newline="") as file:
            return {(int(row["year"]), int(row["month"])): Decimal(row["value"]) for row in csv.DictReader(file)}
