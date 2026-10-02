"""Download Swedish KPI (1980=100) monthly values from two SCB PxWeb tables and merge them into data/index/SE_KPI.csv."""
import csv
import json
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TABLES_FOLDER = "https://api.scb.se/OV0104/v1/doris/sv/ssd/START/PR/PR0101/PR0101A"
# KPItotM stopped at 2025-12; SCB continues the official 1980=100 series in KPI2020M1980.
SERIES = [
    (f"{TABLES_FOLDER}/KPItotM", "KPI, fastställda tal"),
    (f"{TABLES_FOLDER}/KPI2020M1980", "Fastställda KPI-tal enl. 2020=100 ombasat till 1980=100"),
]
OUTPUT = ROOT / "data" / "index" / "SE_KPI.csv"
SOURCES = ROOT / "data" / "index" / "SOURCES.md"


def fetch_json(url: str, payload: dict[str, Any] | None = None) -> Any:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def fetch_series(table_url: str, series_text: str) -> tuple[str, str, dict[tuple[int, int], str]]:
    metadata = fetch_json(table_url)
    variables = {variable["code"]: variable for variable in metadata["variables"]}
    contents = variables["ContentsCode"]
    matches = [code for code, text in zip(contents["values"], contents["valueTexts"]) if text == series_text]
    if len(matches) != 1:
        raise SystemExit(f"Expected one series '{series_text}' in {table_url}, found: {contents['valueTexts']}")
    [content_code] = matches

    data = fetch_json(table_url, {
        "query": [
            {"code": "ContentsCode", "selection": {"filter": "item", "values": [content_code]}},
            {"code": "Tid", "selection": {"filter": "item", "values": variables["Tid"]["values"]}},
        ],
        "response": {"format": "json"},
    })
    values: dict[tuple[int, int], str] = {}
    for entry in data["data"]:
        year, month = entry["key"][-1].split("M")
        value = entry["values"][0]
        if value not in ("..", ""):
            values[(int(year), int(month))] = value
    return metadata["title"], content_code, values


def main() -> None:
    merged: dict[tuple[int, int], str] = {}
    source_lines = []
    for table_url, series_text in SERIES:
        title, content_code, values = fetch_series(table_url, series_text)
        overlap = sorted(merged.keys() & values.keys())
        if overlap:
            raise SystemExit(f"Months present in more than one table: {overlap}")
        merged.update(values)
        source_lines.append(
            f"- SCB, {title}, serie \"{series_text}\" ({content_code}), {table_url}. "
            f"{len(values)} månader, {min(values)[0]}-{min(values)[1]:02d} till {max(values)[0]}-{max(values)[1]:02d}.\n"
        )

    rows = sorted((year, month, value) for (year, month), value in merged.items())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["year", "month", "value"])
        writer.writerows(rows)
    SOURCES.write_text(
        "# Indexkällor\n\n"
        "`SE_KPI.csv` (KPI 1980=100) sammanfogas ur:\n\n"
        + "".join(source_lines)
        + "\nFilen genereras av `scripts/fetch_index.py` och får inte redigeras för hand.\n"
        "Uppdelningen beror på att KPItotM är markerad \"uppdateras ej efter 2025M12\" och att "
        "KPI2020M1980 är SCB:s egen ombasade fortsättning av 1980=100-serien.\n"
        "Skriptet vägrar köra om de två serierna överlappar.\n"
        + f"\nHämtad {date.today().isoformat()}. {len(rows)} månader, senaste {rows[-1][0]}-{rows[-1][1]:02d} ({rows[-1][2]}).\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(rows)} months to {OUTPUT}")


if __name__ == "__main__":
    main()
