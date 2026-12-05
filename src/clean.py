"""Stage 1 - Clean / validate.

Input : data/bronze/images.parquet
Output: data/silver/images_clean.parquet   one row per image + quality flags
        data/silver/coverage.parquet       camera x date x hour: images received vs expected
        data/silver/quality_summary.json   headline numbers for the slides / Data Quality page

Flags
  is_blank      file < 5 KB or almost no pixel variation (camera/platform error image)
  is_corrupt    file cannot be decoded
  is_duplicate  byte-identical to an earlier frame of the same camera (frozen feed)
  brightness    mean grey level 0-255; is_dark = brightness < 60 or hour >= 19
  usable        not blank, not corrupt, not duplicate          -> goes to YOLO
  usable_color  usable and 07:00-17:59 and not dark            -> used for taxi colours
"""
import hashlib
import json

import numpy as np
import pandas as pd
from PIL import Image
from tqdm import tqdm

from config import BRONZE, IMG_DIR, SILVER

BLANK_BYTES = 5_000
DARK_LEVEL = 60
SLOTS_PER_HOUR = 6          # one frame every ~10 minutes


def inspect(path):
    """Return (md5, brightness, pixel_std, ok) for one image file."""
    raw = path.read_bytes()
    md5 = hashlib.md5(raw).hexdigest()
    try:
        im = Image.open(path)
        im.draft("L", (88, 72))            # fast JPEG down-scaled decode
        a = np.asarray(im.convert("L"), dtype=np.float32)
        return md5, float(a.mean()), float(a.std()), True
    except Exception:
        return md5, np.nan, np.nan, False


def main():
    df = pd.read_parquet(BRONZE / "images.parquet")
    res = [inspect(IMG_DIR / p) for p in tqdm(df["path"], desc="inspect")]
    df[["md5", "brightness", "pixel_std", "decodable"]] = pd.DataFrame(res, index=df.index)

    df["is_corrupt"] = ~df["decodable"].astype(bool)
    df["is_blank"] = (df["file_size"] < BLANK_BYTES) | (df["pixel_std"] < 3)
    df = df.sort_values(["camera_id", "ts"])
    df["is_duplicate"] = df.duplicated(["camera_id", "md5"], keep="first") & ~df["is_blank"]
    df["is_dark"] = (df["brightness"] < DARK_LEVEL) | (df["hour"] >= 19)
    df["usable"] = ~(df["is_blank"] | df["is_corrupt"] | df["is_duplicate"])
    df["usable_color"] = df["usable"] & df["hour"].between(7, 17) & ~df["is_dark"]
    df = df.drop(columns=["decodable"])
    df.to_parquet(SILVER / "images_clean.parquet", index=False)

    # coverage: how many frames each camera delivered per hour vs. the ~6 expected
    cov = (df.groupby(["camera_id", "date", "hour"])
             .agg(n_images=("image_id", "size"), n_usable=("usable", "sum"))
             .reset_index())
    full = pd.MultiIndex.from_product(
        [sorted(df.camera_id.unique()), sorted(df.date.unique()), range(6, 21)],
        names=["camera_id", "date", "hour"]).to_frame(index=False)
    cov = full.merge(cov, how="left").fillna({"n_images": 0, "n_usable": 0})
    cov["expected"] = SLOTS_PER_HOUR
    cov["missing"] = (cov["expected"] - cov["n_images"]).clip(lower=0)
    cov.to_parquet(SILVER / "coverage.parquet", index=False)

    worst = cov.groupby(["date", "hour"])["missing"].sum().sort_values(ascending=False).head(5)
    summary = {
        "images_total": int(len(df)),
        "blank": int(df.is_blank.sum()),
        "blank_by_hour": {int(k): int(v) for k, v in df[df.is_blank].groupby("hour").size().items()},
        "corrupt": int(df.is_corrupt.sum()),
        "duplicate": int(df.is_duplicate.sum()),
        "dark": int(df.is_dark.sum()),
        "usable": int(df.usable.sum()),
        "usable_color": int(df.usable_color.sum()),
        "missing_slots_total": int(cov.missing.sum()),
        "worst_hours": {f"{d} {int(h):02d}:00": int(v) for (d, h), v in worst.items()},
    }
    (SILVER / "quality_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
