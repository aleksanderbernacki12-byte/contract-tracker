"""Download Swedish KPI (1980=100) monthly values from SCB's open PxWeb API into data/index/SE_KPI.csv."""
import csv
import json
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TABLE_URL = "https://api.scb.se/OV0104/v1/doris/sv/ssd/START/PR/PR0101/PR0101A/KPItotM"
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


def main() -> None:
    metadata = fetch_json(TABLE_URL)
    variables = {variable["code"]: variable for variable in metadata["variables"]}
    contents = variables["ContentsCode"]
    matches = [
        (code, text) for code, text in zip(contents["values"], contents["valueTexts"]) if text == "KPI, fastställda tal"
    ]
    if len(matches) != 1:
        raise SystemExit(f"Expected one KPI fastställda tal series, found: {contents['valueTexts']}")
    [(content_code, content_text)] = matches

    data = fetch_json(TABLE_URL, {
        "query": [
            {"code": "ContentsCode", "selection": {"filter": "item", "values": [content_code]}},
            {"code": "Tid", "selection": {"filter": "item", "values": variables["Tid"]["values"]}},
        ],
        "response": {"format": "json"},
    })
    rows = []
    for entry in data["data"]:
        year, month = entry["key"][-1].split("M")
        value = entry["values"][0]
        if value not in ("..", ""):
            rows.append((int(year), int(month), value))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["year", "month", "value"])
        writer.writerows(sorted(rows))
    SOURCES.write_text(
        "# Indexkällor\n\n"
        f"- `SE_KPI.csv`: SCB, {metadata['title']}, serie \"{content_text}\" ({content_code}).\n"
        f"  Hämtad {date.today().isoformat()} från {TABLE_URL}. {len(rows)} månader, "
        f"senaste {rows[-1][0]}-{rows[-1][1]:02d} ({sorted(rows)[-1][2]}).\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(rows)} months to {OUTPUT}")


if __name__ == "__main__":
    main()
