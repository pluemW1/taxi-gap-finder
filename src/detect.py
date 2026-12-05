"""Stage 2 - Detect vehicles and people with YOLO.

Input : data/silver/images_clean.parquet (only rows with usable == True)
Output: data/silver/detections.parquet    one row per box:
            image_id, camera_id, cls, conf, x1, y1, x2, y2   (pixels of the original image)
        data/silver/image_counts.parquet  one row per image:
            image_id, camera_id, cars, motorcycles, buses, trucks, persons, vehicles

Runs on NVIDIA GPU / Apple mps / CPU automatically. Work is saved in chunks
(data/silver/_det_parts/) so a crash or Ctrl+C can be resumed by running again.

Usage:  python src/detect.py              # all images
        python src/detect.py --limit 300  # quick test
"""
import argparse
import time

import pandas as pd
import torch
from tqdm import tqdm
from ultralytics import YOLO

from config import IMG_DIR, SILVER

CLASSES = {0: "person", 2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}
CHUNK = 2000


def pick_device():
    if torch.cuda.is_available():
        return 0, True                     # GPU 0, half precision
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps", False
    return "cpu", False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default="yolo11n.pt")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    imgs = pd.read_parquet(SILVER / "images_clean.parquet")
    imgs = imgs[imgs["usable"]].sort_values("image_id").reset_index(drop=True)
    if args.limit:
        imgs = imgs.sample(args.limit, random_state=0).sort_values("image_id").reset_index(drop=True)
    parts_dir = SILVER / ("_det_parts_test" if args.limit else "_det_parts")
    parts_dir.mkdir(exist_ok=True)

    device, half = pick_device()
    print(f"device={device} half={half} images={len(imgs):,}")
    model = YOLO(args.weights)

    t0 = time.time()
    for start in range(0, len(imgs), CHUNK):
        part = parts_dir / f"part_{start:06d}.parquet"
        if part.exists():
            continue                                   # resume support
        chunk = imgs.iloc[start:start + CHUNK]
        rows = []
        for b in tqdm(range(0, len(chunk), args.batch), desc=f"chunk {start // CHUNK + 1}/"
                      f"{(len(imgs) - 1) // CHUNK + 1}", leave=False):
            sub = chunk.iloc[b:b + args.batch]
            paths = [str(IMG_DIR / p) for p in sub["path"]]
            results = model.predict(paths, imgsz=args.imgsz, conf=args.conf, classes=list(CLASSES),
                                    device=device, half=half, verbose=False)
            for (_, r_img), res in zip(sub.iterrows(), results):
                boxes = res.boxes
                for cls, conf, xyxy in zip(boxes.cls.tolist(), boxes.conf.tolist(), boxes.xyxy.tolist()):
                    rows.append((r_img.image_id, r_img.camera_id, CLASSES[int(cls)], round(conf, 3),
                                 *[round(v, 1) for v in xyxy]))
                if len(boxes) == 0:                      # keep images with zero detections
                    rows.append((r_img.image_id, r_img.camera_id, None, None, None, None, None, None))
        pd.DataFrame(rows, columns=["image_id", "camera_id", "cls", "conf", "x1", "y1", "x2", "y2"]) \
          .to_parquet(part, index=False)
        done = min(start + CHUNK, len(imgs))
        rate = (time.time() - t0) / done
        print(f"  {done:,}/{len(imgs):,} images  ({rate * 1000:.0f} ms/img, "
              f"~{rate * (len(imgs) - done) / 60:.1f} min left)")

    det = pd.concat([pd.read_parquet(p) for p in sorted(parts_dir.glob("part_*.parquet"))])
    boxes = det.dropna(subset=["cls"])
    counts = (boxes.pivot_table(index=["image_id", "camera_id"], columns="cls", values="conf",
                                aggfunc="count", fill_value=0)
                   .rename(columns={"car": "cars", "motorcycle": "motorcycles", "bus": "buses",
                                    "truck": "trucks", "person": "persons"}))
    counts = det[["image_id", "camera_id"]].drop_duplicates().merge(
        counts.reset_index(), how="left", on=["image_id", "camera_id"]).fillna(0)
    for c in ["cars", "motorcycles", "buses", "trucks", "persons"]:
        counts[c] = counts.get(c, 0).astype(int)
    counts["vehicles"] = counts[["cars", "motorcycles", "buses", "trucks"]].sum(axis=1)

    suffix = "_test" if args.limit else ""
    boxes.to_parquet(SILVER / f"detections{suffix}.parquet", index=False)
    counts.to_parquet(SILVER / f"image_counts{suffix}.parquet", index=False)
    print(f"done in {(time.time() - t0) / 60:.1f} min | boxes {len(boxes):,} | "
          f"images {len(counts):,} | median vehicles/img {counts.vehicles.median():.0f}")
    print(boxes["cls"].value_counts().to_string())


if __name__ == "__main__":
    main()
