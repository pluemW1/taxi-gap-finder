"""Stage 0 - Ingest.

Reads the raw zip directly (no manual unzip), extracts every image to
data/raw/images/<camera_id>/<camera_id>_<YYYYMMDD>_<HHMMSS>.jpg (ASCII names,
so Thai characters never break paths on Windows), and writes:
  - data/bronze/images.parquet   one row per image
  - data/bronze/cameras.parquet  cleaned camera metadata
"""
import re
import zipfile

import numpy as np
import pandas as pd
from tqdm import tqdm

from config import BRONZE, IMG_DIR, INFO_PATH, ZIP_PATH

NAME_RE = re.compile(r"_(\d{8})_(\d{6})\.jpg$")


def clean_text(s):
    """Normalise one metadata string; return None for junk values."""
    if pd.isna(s):
        return None
    s = str(s).strip()
    if s in ("", "0", "connect BMAcctv"):
        return None
    s = re.sub(r"^\d+/\d+\s+", "", s)   # e.g. "17/5000 Ratchada-..." -> "Ratchada-..."
    s = s.replace("-", " ") if re.search(r"[฀-๿]", s) else s  # Thai names use '-' as space
    return re.sub(r"\s+", " ", s)


def load_cameras() -> pd.DataFrame:
    cam = pd.read_csv(INFO_PATH, encoding="utf-8")
    cam["camera_id"] = cam["camera_id"].astype(int)
    for col in ["location", "location_detail", "location_en", "location_detail_en"]:
        cam[col + "_clean"] = cam[col].map(clean_text)
    # display name: English if we have it, otherwise the Thai name
    cam["name"] = cam["location_en_clean"].fillna(cam["location_clean"])
    cam["direction"] = cam["location_detail_en_clean"].fillna(cam["location_detail_clean"])
    cam["subnet"] = cam["ip_address"].str.split(".").str[:3].str.join(".")
    cam["meta_issue"] = np.where(cam["location_en_clean"].isna(), "missing_en_name", None)
    keep = ["camera_id", "name", "direction", "location", "location_detail",
            "latitude", "longitude", "subnet", "image_count", "meta_issue"]
    return cam[keep]


def ingest_images() -> pd.DataFrame:
    rows = []
    with zipfile.ZipFile(ZIP_PATH) as z:
        infos = [i for i in z.infolist() if i.filename.lower().endswith(".jpg")]
        for info in tqdm(infos, desc="extract"):
            m = NAME_RE.search(info.filename)
            if not m:
                continue
            cam = int(info.filename.split("/")[-2])
            date, time = m.groups()
            image_id = f"{cam}_{date}_{time}"
            out = IMG_DIR / str(cam) / f"{image_id}.jpg"
            if not out.exists():
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(info))
            rows.append({
                "image_id": image_id,
                "camera_id": cam,
                "ts": pd.to_datetime(date + time, format="%Y%m%d%H%M%S"),
                "file_size": info.file_size,
                "path": str(out.relative_to(IMG_DIR)),
                "orig_name": info.filename,
            })
    df = pd.DataFrame(rows)
    df["date"] = df["ts"].dt.date.astype(str)
    df["hour"] = df["ts"].dt.hour
    df["weekday"] = df["ts"].dt.day_name()
    df["is_weekend"] = df["ts"].dt.dayofweek >= 5
    # 10-minute slot the image belongs to (used later to find missing slots)
    df["slot"] = df["ts"].dt.floor("10min")
    return df


def main():
    cams = load_cameras()
    imgs = ingest_images()
    cams.to_parquet(BRONZE / "cameras.parquet", index=False)
    imgs.to_parquet(BRONZE / "images.parquet", index=False)

    print(f"cameras: {len(cams)}  (metadata issues: {cams['meta_issue'].notna().sum()})")
    print(f"images : {len(imgs):,}  from {imgs['ts'].min()} to {imgs['ts'].max()}")
    print(f"images per camera: {imgs.groupby('camera_id').size().min()}-{imgs.groupby('camera_id').size().max()}")
    print("unknown cameras in images:", sorted(set(imgs.camera_id) - set(cams.camera_id)))


if __name__ == "__main__":
    main()
