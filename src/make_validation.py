"""Build a YOLO validation pack: frames for manual counting (4 conditions).

Output: data/validation/manifest.csv   one row per frame (sample_id, stratum, YOLO counts)
        data/validation/boxes.csv      every YOLO box with its number (box_id) per frame
        data/validation/images/V01.jpg left = clean frame, right = numbered YOLO boxes (2x zoom)

Strata (12 frames each by default, max 1 frame per camera per stratum, 2 per camera overall):
  day    08-16 h, not the rainy afternoon
  dense  daytime frames in the top 10% of YOLO vehicle counts
  rain   29 Aug 13:00-16:59 (roads visibly wet in the images)
  night  19:00-21:00

Usage:  python src/make_validation.py            then   streamlit run src/validate_app.py
"""
import argparse

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

from config import DATA, IMG_DIR, SILVER

VAL = DATA / "validation"
COLORS = {"car": "#7CFC00", "truck": "#7CFC00", "bus": "#7CFC00", "motorcycle": "#00C8FF", "person": "#FF2DFF"}


def pick(pool, n, used_imgs, cam_count, rng):
    pool = pool[~pool.image_id.isin(used_imgs)].sample(frac=1, random_state=int(rng.integers(1e9)))
    out, cams = [], set()
    for r in pool.itertuples():
        if r.camera_id in cams or cam_count.get(r.camera_id, 0) >= 2:
            continue
        out.append(r.image_id); cams.add(r.camera_id)
        cam_count[r.camera_id] = cam_count.get(r.camera_id, 0) + 1
        if len(out) == n:
            break
    used_imgs.update(out)
    return out


def render(row, boxes):
    im = Image.open(IMG_DIR / row.path).convert("RGB")
    im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    right = im.copy()
    d = ImageDraw.Draw(right)
    for b in boxes.itertuples():
        x1, y1, x2, y2 = (v * 2 for v in (b.x1, b.y1, b.x2, b.y2))
        c = COLORS.get(b.cls, "white")
        d.rectangle([x1, y1, x2, y2], outline=c, width=2)
        d.rectangle([x1, y1, x1 + 7 * len(str(b.box_id)) + 4, y1 + 12], fill="black")
        d.text((x1 + 2, y1), str(b.box_id), fill=c)
    out = Image.new("RGB", (im.width * 2 + 10, im.height), "white")
    out.paste(im, (0, 0)); out.paste(right, (im.width + 10, 0))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-stratum", type=int, default=12)
    ap.add_argument("--test", action="store_true")
    args = ap.parse_args()
    suffix = "_test" if args.test else ""
    det = pd.read_parquet(SILVER / f"detections{suffix}.parquet")
    counts = pd.read_parquet(SILVER / f"image_counts{suffix}.parquet")
    imgs = pd.read_parquet(SILVER / "images_clean.parquet")
    fr = counts.merge(imgs[["image_id", "date", "hour", "path", "is_dark"]], on="image_id")

    day_mask = fr.hour.between(7, 17)
    dense_cut = fr.loc[day_mask, "vehicles"].quantile(0.9)
    rain = (fr.date == "2026-08-29") & fr.hour.between(13, 16)
    strata = {
        "dense": fr[day_mask & (fr.vehicles >= dense_cut) & ~rain],
        "rain": fr[rain],
        "night": fr[fr.hour >= 19],
        "day": fr[fr.hour.between(8, 16) & ~rain & ~fr.is_dark],
    }
    rng, used, cam_count, rows = np.random.default_rng(42), set(), {}, []
    for name, pool in strata.items():
        for iid in pick(pool, args.per_stratum, used, cam_count, rng):
            rows.append((name, iid))
    man = pd.DataFrame(rows, columns=["stratum", "image_id"]).sample(frac=1, random_state=1).reset_index(drop=True)
    man["sample_id"] = [f"V{i + 1:02d}" for i in range(len(man))]
    man = man.merge(fr[["image_id", "camera_id", "date", "hour", "path", "cars", "trucks", "buses",
                        "motorcycles", "persons"]], on="image_id")
    man["yolo_four_plus"] = man.cars + man.trucks + man.buses
    man["yolo_two_wheel"] = man.motorcycles
    man["yolo_persons"] = man.persons

    (VAL / "images").mkdir(parents=True, exist_ok=True)
    all_boxes = []
    for r in man.itertuples():
        b = det[det.image_id == r.image_id].sort_values(["y1", "x1"]).reset_index(drop=True)
        b["box_id"] = b.index + 1
        b["sample_id"] = r.sample_id
        all_boxes.append(b[["sample_id", "box_id", "cls", "conf", "x1", "y1", "x2", "y2"]])
        render(r, b).save(VAL / "images" / f"{r.sample_id}.jpg", quality=90)
    pd.concat(all_boxes).to_csv(VAL / "boxes.csv", index=False)
    man = man.sort_values("sample_id").reset_index(drop=True)
    # two counters: alternate inside each condition so both get the same mix (dense frames are slow)
    man["assigned_set"] = man.groupby("stratum").cumcount() % 2 + 1
    keep = ["sample_id", "stratum", "image_id", "camera_id", "date", "hour",
            "yolo_four_plus", "yolo_two_wheel", "yolo_persons", "assigned_set"]
    man[keep].to_csv(VAL / "manifest.csv", index=False)
    print(f"validation pack: {len(man)} frames -> {VAL}")
    print(man.groupby("stratum")[["yolo_four_plus", "yolo_two_wheel", "yolo_persons"]].mean().round(1).to_string())
    print(man.groupby(["assigned_set", "stratum"]).size().unstack(fill_value=0).to_string())


if __name__ == "__main__":
    main()
