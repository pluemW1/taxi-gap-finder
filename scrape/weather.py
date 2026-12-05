import csv
import hashlib
import json
from datetime import date, timedelta

from common import RAW, as_json, fetch, output

URL = "https://archive-api.open-meteo.com/v1/archive"
DATES = [(date(2026, 8, 25) + timedelta(days=n)).isoformat() for n in range(7)]


def main():
    with (RAW / "cctv_info.csv").open(encoding="utf-8-sig", newline="") as f:
        cameras = list(csv.DictReader(f))
    rows = []
    for start in range(0, len(cameras), 25):
        group = cameras[start:start + 25]
        params = dict(latitude=",".join(c["latitude"] for c in group),
                      longitude=",".join(c["longitude"] for c in group),
                      timezone="Asia/Bangkok", daily="precipitation_sum",
                      start_date=DATES[0], end_date=DATES[-1])
        key = hashlib.sha256(json.dumps(params).encode()).hexdigest()[:16]

        def decode(raw):
            payload = as_json(raw)
            stations = payload if isinstance(payload, list) else [payload]
            records = []
            if len(stations) != len(group):
                raise ValueError("Open-Meteo returned a different number of locations")
            for i, station in enumerate(stations):
                daily = station["daily"]
                if station.get("location_id", i) != i or daily["time"] != DATES:
                    raise ValueError("Unexpected location order or dates")
                for day, rain in zip(DATES, daily["precipitation_sum"], strict=True):
                    records.append(dict(camera_id=group[i]["camera_id"], date=day, precip_mm=rain))
            return records

        rows.extend(fetch(f"weather_{key}.json", [URL], decode, params=params))
    output("weather_daily.csv", ["camera_id", "date", "precip_mm"], rows)


if __name__ == "__main__":
    main()
