"""Create FAKE gold tables with the agreed schema so the dashboard and the
analysis notebook can be built before the real pipeline output exists.

Run:  python src/make_mock_data.py
Replace later by the real files written by the pipeline (same names, same columns).
Every mock file has a column  is_mock = True  so nobody mistakes it for results.
"""
import sys

import numpy as np
import pandas as pd

from config import GOLD, INFO_PATH

# Safety: never overwrite REAL gold files with mock ones (use --force to override)
if "--force" not in sys.argv:
    for f in ["camera_features", "camera_hour", "gap_scores"]:
        p = GOLD / f"{f}.parquet"
        if p.exists():
            existing = pd.read_parquet(p, columns=None)
            if "is_mock" not in existing.columns or not existing["is_mock"].all():
                sys.exit(f"STOP: {p} already holds REAL data - not overwriting. "
                         "Run with --force only if you really want mock data back.")

rng = np.random.default_rng(42)
cams = pd.read_csv(INFO_PATH, encoding="utf-8")
cams = cams.rename(columns={"location_en": "name", "latitude": "lat", "longitude": "lon"})
cams["name"] = cams["name"].fillna(cams["location"])

# ---- gold/camera_features.parquet ------------------------------------------------
feat = cams[["camera_id", "name", "lat", "lon"]].copy()
for col, lam in [("n_station", 1), ("n_mall", 1.5), ("n_hospital", 0.5), ("n_hotel", 6),
                 ("n_office", 8), ("n_busstop", 12), ("n_taxistand", 0.5)]:
    feat[col] = rng.poisson(lam, len(feat))
feat["dist_station_m"] = rng.uniform(50, 2500, len(feat)).round(0)
feat["is_mock"] = True

# ---- gold/camera_hour.parquet ----------------------------------------------------
dates = pd.date_range("2026-08-25", "2026-08-31").strftime("%Y-%m-%d")
rows = []
for cid in cams["camera_id"]:
    base_cars, base_taxi, base_ppl = rng.uniform(2, 15), rng.uniform(0, 0.2), rng.uniform(0, 2.5)
    for d in dates:
        for h in range(6, 21):
            rush = 1.6 if h in (7, 8, 17, 18) else 1.0
            n = 6
            rows.append({
                "camera_id": cid, "date": d, "hour": h, "n_frames": n,
                "cars": rng.poisson(base_cars * rush * n),
                "taxis": rng.poisson(base_taxi * n) if 7 <= h <= 17 else 0,
                "persons": rng.poisson(base_ppl * n),
            })
ch = pd.DataFrame(rows)
ch["is_mock"] = True

# ---- gold/gap_scores.parquet -----------------------------------------------------
gap = []
for slot in ["morning", "afternoon"]:
    g = feat[["camera_id"]].copy()
    g["slot"] = slot
    g["taxi_rate"] = rng.uniform(0, 0.25, len(g)).round(3)
    g["demand"] = rng.normal(0, 1, len(g)).round(3)
    g["gap"] = (g["demand"] - (g["taxi_rate"] - g["taxi_rate"].mean()) / g["taxi_rate"].std()).round(3)
    g["rank"] = g["gap"].rank(ascending=False).astype(int)
    g["insufficient_data"] = rng.random(len(g)) < 0.15
    gap.append(g)
gap = pd.concat(gap)
gap["is_mock"] = True

feat.to_parquet(GOLD / "camera_features.parquet", index=False)
ch.to_parquet(GOLD / "camera_hour.parquet", index=False)
gap.to_parquet(GOLD / "gap_scores.parquet", index=False)
print("MOCK data written to", GOLD)
print(" camera_features", feat.shape, "| camera_hour", ch.shape, "| gap_scores", gap.shape)
