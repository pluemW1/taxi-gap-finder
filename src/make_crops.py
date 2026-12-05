"""Stage 3a - Car crops, colour features and the labeling pack.

Input : data/silver/detections.parquet, data/silver/images_clean.parquet
Output: data/silver/car_crops.parquet  one row per car box in daylight images, with colour
                                       features (used by the taxi classifier in taxi.py)
        data/label/manifest.csv        300 crops to label, split into 3 sets (one per member)
        data/label/crops/*.jpg         the crop (zoomed)    } small files, committed to git
        data/label/context/*.jpg       full frame + red box } so teammates can label too

Sampling for labels: taxis are only ~4% of cars, so a purely random sample would hold
~12 taxis. We oversample "colourful" cars (candidates) and keep a random slice of plain
cars to check the colour pre-filter does not drop real taxis. Each row stores its
sampling weight so precision/recall can be re-weighted to the full population.

Usage:  python src/make_crops.py
"""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw
from tqdm import tqdm

from config import DATA, IMG_DIR, SILVER

MIN_AREA = 400          # px^2 - smaller boxes are too few pixels to judge colour
MIN_CONF = 0.35
CAND_FRAC = 0.12        # share of saturated pixels for a car to count as "colourful"
LABEL_DIR = DATA / "label"


def colour_features(crop: Image.Image):
    hsv = np.asarray(crop.convert("HSV"), dtype=np.float32)
    h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255
    col = (s > 0.30) & (v > 0.30)
    frac = float(col.mean())
    hue = float(np.median(h[col])) if col.sum() > 5 else -1.0
    hist = np.histogram(h[col], bins=12, range=(0, 360))[0].astype(np.float32)
    hist = hist / hist.sum() if hist.sum() else hist
    return frac, hue, float(v.mean()), hist


def process_image(job):
    """Worker: open one image, return colour features for each of its car boxes."""
    path, boxes = job
    out = []
    try:
        im = Image.open(IMG_DIR / path).convert("RGB")
    except Exception:
        return out
    for crop_id, x1, y1, x2, y2 in boxes:
        frac, hue, val, hist = colour_features(im.crop((int(x1), int(y1), int(x2), int(y2))))
        out.append((crop_id, frac, hue, val, *hist.tolist()))
    return out


def hue_group(h):
    if 290 <= h <= 350:
        return "pinkish"
    if 40 <= h <= 110:
        return "yellow_green"
    return "other_colour"


def save_label_pack(sample, imgs):
    (LABEL_DIR / "crops").mkdir(parents=True, exist_ok=True)
    (LABEL_DIR / "context").mkdir(parents=True, exist_ok=True)
    for r in tqdm(sample.itertuples(), total=len(sample), desc="label pack"):
        im = Image.open(IMG_DIR / imgs.at[r.image_id, "path"]).convert("RGB")
        w, h = r.x2 - r.x1, r.y2 - r.y1
        pad = 0.2
        box = (max(0, r.x1 - pad * w), max(0, r.y1 - pad * h),
               min(im.width, r.x2 + pad * w), min(im.height, r.y2 + pad * h))
        crop = im.crop(tuple(int(v) for v in box))
        scale = 200 / max(crop.size)
        crop.resize((int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS) \
            .save(LABEL_DIR / "crops" / f"{r.crop_id}.jpg", quality=90)
        ctx = im.copy()
        ImageDraw.Draw(ctx).rectangle([r.x1 - 2, r.y1 - 2, r.x2 + 2, r.y2 + 2], outline="red", width=2)
        ctx.save(LABEL_DIR / "context" / f"{r.crop_id}.jpg", quality=80)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-label", type=int, default=300)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--test", action="store_true", help="use detections_test.parquet")
    ap.add_argument("--new-labels", action="store_true", help="rebuild the label pack (old labels become unusable)")
    args = ap.parse_args()

    det = pd.read_parquet(SILVER / ("detections_test.parquet" if args.test else "detections.parquet"))
    imgs = pd.read_parquet(SILVER / "images_clean.parquet").set_index("image_id")
    cars = det[(det["cls"] == "car") & (det["conf"] >= MIN_CONF)].copy()
    cars = cars[cars["image_id"].map(imgs["usable_color"]).fillna(False).astype(bool)]
    cars["area"] = (cars.x2 - cars.x1) * (cars.y2 - cars.y1)
    cars = cars[cars["area"] >= MIN_AREA].reset_index(drop=True)
    cars["crop_id"] = cars["image_id"] + "_" + cars.groupby("image_id").cumcount().astype(str)
    print(f"car crops in daylight images: {len(cars):,} from {cars.image_id.nunique():,} images")

    jobs = [(imgs.at[iid, "path"],
             list(g[["crop_id", "x1", "y1", "x2", "y2"]].itertuples(index=False, name=None)))
            for iid, g in cars.groupby("image_id")]
    feats = []
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for res in tqdm(ex.map(process_image, jobs, chunksize=64), total=len(jobs), desc="colour"):
            feats.extend(res)
    cols = ["crop_id", "col_frac", "hue_med", "val_mean"] + [f"hue_h{i:02d}" for i in range(12)]
    cars = cars.merge(pd.DataFrame(feats, columns=cols), on="crop_id")
    cars["candidate"] = cars["col_frac"] >= CAND_FRAC
    cars["hue_group"] = np.where(cars["candidate"], cars["hue_med"].map(hue_group), "plain")
    cars.to_parquet(SILVER / "car_crops.parquet", index=False)
    print(f"candidates (colourful): {cars.candidate.sum():,} ({cars.candidate.mean():.1%})")
    print(cars["hue_group"].value_counts().to_string())

    # ---- labeling sample: 2/3 colourful (spread over hue groups) + 1/3 plain -------------
    # Never replace a label pack that people already labelled (re-runs / Prefect flow).
    if (LABEL_DIR / "manifest.csv").exists() and not args.new_labels:
        print("label pack already exists -> kept (use --new-labels to rebuild it)")
        return
    rng = np.random.default_rng(7)
    n_cand, n_plain = int(args.n_label * 2 / 3), args.n_label - int(args.n_label * 2 / 3)
    parts = []
    groups = ["yellow_green", "pinkish", "other_colour"]
    for g in groups:
        pool = cars[cars.hue_group == g]
        k = min(len(pool), n_cand // len(groups))
        parts.append(pool.sample(k, random_state=int(rng.integers(1e9))).assign(stratum=g))
    plain = cars[cars.hue_group == "plain"]
    parts.append(plain.sample(min(n_plain, len(plain)), random_state=1).assign(stratum="plain"))
    sample = pd.concat(parts)
    pop = cars["hue_group"].value_counts()
    sample["sample_weight"] = sample["stratum"].map(pop) / sample["stratum"].map(sample["stratum"].value_counts())
    sample = sample.sample(frac=1, random_state=3).reset_index(drop=True)
    sample["assigned_set"] = sample.index % 3 + 1

    save_label_pack(sample, imgs)
    keep = ["crop_id", "image_id", "camera_id", "x1", "y1", "x2", "y2", "col_frac", "hue_med",
            "stratum", "sample_weight", "assigned_set"]
    sample[keep].to_csv(LABEL_DIR / "manifest.csv", index=False)
    print(f"label pack: {len(sample)} crops -> {LABEL_DIR}")
    print(sample.groupby(["assigned_set", "stratum"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
