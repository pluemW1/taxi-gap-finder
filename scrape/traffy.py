from datetime import datetime
from zoneinfo import ZoneInfo

from common import fetch, as_json, output

URL = "https://publicapi.traffy.in.th/share/teamchadchart/search"
KEYWORDS = {
    "จราจร": ["รถติด", "จราจร", "สัญญาณไฟ", "ไฟจราจร"],
    "จอดขวาง": ["จอดรถ", "จอดขวาง", "กีดขวาง", "จอดซ้อน", "จอดบน"],
    "อุบัติเหตุ": ["อุบัติเหตุ", "รถชน", "ชนกัน", "คว่ำ"],
    "น้ำท่วม": ["น้ำท่วม", "น้ำขัง", "ท่วมขัง"],
    "ทางเท้า": ["ทางเท้า", "ฟุตบาท"],
    "แท็กซี่": ["แท็กซี่", "แท็กซี", "taxi"],
}
FIELDS = "ticket_id ts_local lat lon state categories is_taxi_related description".split()


def parse_page(raw):
    page = as_json(raw)
    total = int(page["total"])
    records = page["results"]
    if not isinstance(records, list) or (total and not records):
        raise ValueError("Missing Traffy page records")
    return total, records


def convert(item):
    desc = item.get("description") or ""
    labels = [k for k, words in KEYWORDS.items() if any(w in desc.casefold() for w in words)]
    coords = item.get("coords") or [None, None]
    lon, lat = [float(x) if x not in ("", None) else None for x in coords]
    ts = datetime.fromisoformat(item["timestamp"])
    if ts.tzinfo is None:
        raise ValueError("Missing source timezone")
    return dict(ticket_id=item["ticket_id"], ts_local=ts.astimezone(ZoneInfo("Asia/Bangkok")).isoformat(),
                lat=lat, lon=lon, state=item.get("state"), categories="|".join(labels),
                is_taxi_related="แท็กซี่" in labels, description=desc[:300])


def main():
    rows = []
    offset = 0
    total = None
    while total is None or offset < total:
        params = dict(start="2026-08-25", end="2026-08-31", limit=1000, offset=offset)
        count, records = fetch(f"traffy_20260825_31_{offset}.json", [URL], parse_page, params=params)
        if total is not None and count != total:
            raise ValueError("Traffy total changed between pages")
        total = count
        rows.extend(convert(record) for record in records)
        offset += 1000
    if len(rows) != total or len({r["ticket_id"] for r in rows}) != total:
        raise ValueError("Traffy page count or unique ticket count differs from API total")
    output("traffy.csv", FIELDS, rows)


if __name__ == "__main__":
    main()
