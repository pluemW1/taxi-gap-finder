"""Stage 5 - Enrich cameras with what is around them (OSM points from B's scraper).

Input : data/bronze/cameras.parquet, data/raw/osm_poi.csv (scrape/osm.py, by B),
        data/silver/image_counts.parquet + images_clean.parquet (to flag weak cameras)
Output: data/gold/camera_features.parquet
        camera_id, name, lat, lon,
        n_station, n_mall, n_hospital, n_hotel, n_office, n_busstop, n_taxistand  (within 500 m)
        dist_station_m   distance to the nearest rail station
        yolo_weak        True if YOLO finds < 1 vehicle per daytime frame (camera angle problem)
        is_mock = False
"""
import numpy as np
import pandas as pd

from config import BRONZE, GOLD, RAW, SILVER

RADIUS_M = 500
CATS = {"station": "n_station", "mall": "n_mall", "hospital": "n_hospital", "hotel": "n_hotel",
        "office": "n_office", "bus_stop": "n_busstop", "taxi_stand": "n_taxistand"}


def haversine_m(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * np.arcsin(np.sqrt(a))


def main():
    poi_path = RAW / "osm_poi.csv"
    if not poi_path.exists():
        raise SystemExit("waiting for data/raw/osm_poi.csv from B (scrape/osm.py)")
    cams = pd.read_parquet(BRONZE / "cameras.parquet").rename(columns={"latitude": "lat", "longitude": "lon"})
    poi = pd.read_csv(poi_path).dropna(subset=["lat", "lon"])
    unknown = set(poi.category) - set(CATS)
    if unknown:
        print("ignoring unknown categories:", unknown)

    # distance matrix: cameras x POIs (100 x ~6k, fine in memory)
    d = haversine_m(cams.lat.to_numpy()[:, None], cams.lon.to_numpy()[:, None],
                    poi.lat.to_numpy()[None, :], poi.lon.to_numpy()[None, :])
    feat = cams[["camera_id", "name", "lat", "lon"]].copy()
    for cat, col in CATS.items():
        mask = (poi.category == cat).to_numpy()
        feat[col] = (d[:, mask] <= RADIUS_M).sum(axis=1) if mask.any() else 0
    st = (poi.category == "station").to_numpy()
    feat["dist_station_m"] = d[:, st].min(axis=1).round(0) if st.any() else np.nan

    # weak cameras: YOLO sees < 1 vehicle per daytime frame on median
    counts = pd.read_parquet(SILVER / "image_counts.parquet")
    imgs = pd.read_parquet(SILVER / "images_clean.parquet")[["image_id", "hour"]]
    day = counts.merge(imgs, on="image_id")
    day = day[day.hour.between(8, 17)]
    med = day.groupby("camera_id").vehicles.median()
    feat["yolo_weak"] = feat.camera_id.map(med).fillna(0) < 1
    feat["is_mock"] = False
    feat.to_parquet(GOLD / "camera_features.parquet", index=False)

    print(f"camera_features: {len(feat)} cameras | weak cameras: {sorted(feat[feat.yolo_weak].camera_id)}")
    print(feat[list(CATS.values()) + ["dist_station_m"]].describe().loc[["mean", "50%", "max"]].round(1).to_string())


if __name__ == "__main__":
    main()
