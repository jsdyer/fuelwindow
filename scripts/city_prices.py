"""Collect comparable urban gasoline prices from Statistics Canada table 18-10-0001-01."""
import csv
from datetime import datetime, timezone
import io
import json
import math
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "https://www150.statcan.gc.ca/n1/tbl/csv/18100001-eng.zip"
TABLE = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000101"
FUEL = "Regular unleaded gasoline at self service filling stations"
LIMIT = 5_000_000


def download():
    request = Request(ARCHIVE, headers={"User-Agent": "CoolCode Fuel Window (+https://coolcode.ca/fuelwindow/)"})
    with urlopen(request, timeout=45) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Source archive exceeds the download limit")
    return data


def city_months(rows, minimum_cities=12):
    observations = {}
    for row in rows:
        if None in row or None in row.values():
            raise ValueError("Malformed Statistics Canada row")
        if row["Type of fuel"] != FUEL or row["GEO"] == "Canada":
            continue
        month, vector, city = row["REF_DATE"], row["VECTOR"], row["GEO"]
        if not re.fullmatch(r"\d{4}-(?:0[1-9]|1[0-2])", month) or not re.fullmatch(r"v\d+", vector) or not city:
            raise ValueError("Invalid Statistics Canada period, vector or city")
        if row["UOM"] != "Cents per litre" or row["SCALAR_FACTOR"] != "units":
            raise ValueError("Statistics Canada price units changed")
        period = observations.setdefault(month, {})
        if vector in period:
            raise ValueError("Duplicate city observation for the same month")
        value = None
        if row["VALUE"] and row["STATUS"].strip().lower() not in {"x", "f", "..", "..."}:
            value = float(row["VALUE"])
            if not math.isfinite(value) or value <= 0:
                raise ValueError("Invalid published price")
        period[vector] = (city, value)
    months = sorted(observations)[-24:]
    if not months or sum(v is not None for c, v in observations[months[-1]].values()) < minimum_cities:
        raise ValueError("Latest monthly city edition is incomplete")
    # Suppressed prices still have a row. A missing month or a lost series
    # would otherwise look like an ordinary unpublished price.
    for earlier, later in zip(months, months[1:]):
        year, number = map(int, earlier.split("-"))
        expected = f"{year + 1}-01" if number == 12 else f"{year}-{number + 1:02d}"
        if later != expected:
            raise ValueError(f"Missing gasoline observation month {expected}")
        if observations[earlier].keys() - observations[later].keys():
            raise ValueError(f"City series missing from {later}")
    cities = {}
    by_name = {}
    for month in months:
        for vector, (city, value) in observations[month].items():
            record = cities.setdefault(vector, {"id": vector, "city": city, "prices": {}})
            if record["city"] != city or by_name.setdefault(city, vector) != vector:
                raise ValueError(f"Ambiguous city or vector for {city} ({vector})")
            if value is not None:
                record["prices"][month] = value
    months = [month for month in months if any(value is not None for _, value in observations[month].values())]
    return {"source": TABLE, "fuel": FUEL, "unit": "cents per litre", "edition": months[-1],
            "months": months, "cities": sorted(cities.values(), key=lambda r: r["city"]),
            "city_count": sum(v is not None for c, v in observations[months[-1]].values())}


def refresh(previous, fetch=download, now=None):
    now = now or datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        with ZipFile(io.BytesIO(fetch())) as archive:
            table = archive.getinfo("18100001.csv")
            if table.file_size > 35_000_000:
                raise ValueError("Statistics Canada table exceeds extraction limit")
            with archive.open(table) as raw:
                rows = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
                if not rows.fieldnames or len(set(rows.fieldnames)) != len(rows.fieldnames):
                    raise ValueError("Missing or duplicate Statistics Canada column")
                snapshot = city_months(rows)
        if previous:
            if snapshot["edition"] < previous["edition"] or len(snapshot["months"]) < len(previous.get("months", [])):
                raise ValueError("Statistics Canada edition moved backwards or lost history")
            incoming = {row["id"]: row["city"] for row in snapshot["cities"]}
            if any(incoming.get(row["id"]) != row["city"] for row in previous["cities"]):
                raise ValueError("Existing city series changed or disappeared")
        return {**snapshot, "status": "ok", "checked_at": now}
    except (OSError, ValueError, KeyError, csv.Error, EOFError, BadZipFile) as exc:
        if previous is None:
            raise
        return {**previous, "status": "retained", "last_attempt_at": now, "last_error": type(exc).__name__}


def main():
    target = ROOT / "web/data/city-prices.json"
    previous = json.loads(target.read_text()) if target.exists() else None
    data = refresh(previous)
    with NamedTemporaryFile("w", dir=target.parent, delete=False, encoding="utf-8") as output:
        json.dump(data, output, ensure_ascii=False, indent=2)
        output.write("\n")
        temporary = Path(output.name)
    temporary.chmod(0o644)
    temporary.replace(target)
    print(data["status"], data["edition"], data["city_count"], "city and urban-area gasoline averages")


if __name__ == "__main__":
    main()
