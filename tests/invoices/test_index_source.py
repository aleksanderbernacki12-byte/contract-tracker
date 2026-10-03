from decimal import Decimal
from pathlib import Path

from contract_tracker.invoices.index_source import LocalIndexTable


def write_table(directory: Path) -> None:
    (directory / "SE_KPI.csv").write_text("year,month,value\n2024,10,415.93\n2025,10,419.12\n", encoding="utf-8")


def test_value_is_read_as_decimal(tmp_path: Path) -> None:
    write_table(tmp_path)
    assert LocalIndexTable(tmp_path).value("SE_KPI", 2024, 10) == Decimal("415.93")


def test_missing_month_is_none(tmp_path: Path) -> None:
    write_table(tmp_path)
    assert LocalIndexTable(tmp_path).value("SE_KPI", 2026, 10) is None


def test_unknown_series_is_none(tmp_path: Path) -> None:
    write_table(tmp_path)
    assert LocalIndexTable(tmp_path).value("SE_KPIF", 2024, 10) is None


def test_default_directory_holds_the_committed_kpi_table() -> None:
    assert LocalIndexTable().value("SE_KPI", 2023, 10) is not None


def test_has_series_tells_a_missing_table_from_a_missing_month(tmp_path: Path) -> None:
    write_table(tmp_path)
    table = LocalIndexTable(tmp_path)
    assert table.has_series("SE_KPI")
    assert not table.has_series("SE_KPIF")
