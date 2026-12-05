"""Cache only validated responses and atomically publish each finished CSV."""
import csv
import io
import json
import tempfile
import time
from pathlib import Path

import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
CACHE = RAW / "scrape_cache"
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "TaxiGapFinder/1.0 (student project; https://github.com/pluemW1/taxi-gap-finder)"
_last_request = 0.0


def atomic_write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(content)
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def as_json(raw):
    return json.loads(raw)


def fetch(key, urls, decode, *, params=None, timeout=45):
    global _last_request
    path = CACHE / key
    if path.exists():
        return decode(path.read_bytes())
    for attempt in range(max(4, len(urls) * 2)):
        url = urls[attempt % len(urls)]
        time.sleep(max(0, 1.2 - (time.monotonic() - _last_request)))
        _last_request = time.monotonic()
        try:
            response = SESSION.get(url, params=params, timeout=timeout)
            response.raise_for_status()
            result = decode(response.content)
        except (requests.RequestException, ValueError, KeyError) as exc:
            if attempt + 1 == max(4, len(urls) * 2):
                raise
            print(f"{key}: {type(exc).__name__}: {str(exc)[:130]} (retry)", flush=True)
            time.sleep(2 ** attempt)
            continue
        atomic_write(path, response.content)
        return result


def output(name, fields, rows):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
    atomic_write(RAW / name, buf.getvalue().encode("utf-8"))
    print(f"{name}: {len(rows):,} rows", flush=True)
