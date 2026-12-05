"""Turn pipeline results into pictures for the slides and the dashboard.

Usage:
  python src/visualize.py                 # all figures below
  python src/visualize.py --camera 1070   # also: one camera through the day

Writes to reports/figures/:
  detections_examples.jpg   frames with YOLO boxes (rush hour / noon / evening / rain / night)
  camera_<id>_day.jpg       one camera across a day (with --camera)
  data_quality_examples.jpg blank frame, wrong on-screen clocks, dark frame
  missing_heatmap.png       frames missing per date x hour (all cameras)
  taxi_gallery.jpg          taxis found by the classifier (after taxi.py has run)

draw_boxes(image_id) can be imported by the dashboard.
"""
import argparse
from pathlib import Path

import matplotlib
import pandas as pd
from PIL import Image, ImageDraw

from config import IMG_DIR, ROOT, SILVER

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FIG = ROOT / "reports" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
COLORS = {"car": "#7CFC00", "motorcycle": "#FF3B30", "bus": "#00C8FF", "truck": "#FF9500",
          "person": "#FF2DFF", "taxi_yellow_green": "#B5D334", "taxi_pink": "#E64C8C",
          "taxi_other": "#FFD60A"}


def _load():
    imgs = pd.read_parquet(SILVER / "images_clean.parquet").set_index("image_id")
    det_path = SILVER / "detections.parquet"
    if not det_path.exists():
        det_path = SILVER / "detections_test.parquet"
    det = pd.read_parquet(det_path)
    taxi_path = SILVER / "taxi_crops.parquet"
    taxis = pd.read_parquet(taxi_path) if taxi_path.exists() else None
    return imgs, det, taxis


def draw_boxes(image_id, imgs, det, taxis=None, label=True):
    """Return a PIL image with YOLO boxes; taxis (if known) drawn thicker in taxi colours."""
    im = Image.open(IMG_DIR / imgs.at[image_id, "path"]).convert("RGB")
    d = ImageDraw.Draw(im)
    boxes = det[det.image_id == image_id]
    taxi_boxes = taxis[(taxis.image_id == image_id) & taxis.is_taxi] if taxis is not None else None
    for b in boxes.itertuples():
        d.rectangle([b.x1, b.y1, b.x2, b.y2], outline=COLORS.get(b.cls, "white"), width=1)
    if taxi_boxes is not None:
        for t in taxi_boxes.itertuples():
            d.rectangle([t.x1 - 1, t.y1 - 1, t.x2 + 1, t.y2 + 1], outline=COLORS.get(t.taxi_class, "#FFD60A"), width=3)
            d.text((t.x1, max(0, t.y1 - 10)), "TAXI", fill=COLORS.get(t.taxi_class, "#FFD60A"))
    if label:
        n = boxes.cls.value_counts()
        txt = f"cam {imgs.at[image_id, 'camera_id']}  {imgs.at[image_id, 'ts']:%a %d %b %H:%M}  " \
              f"car {n.get('car', 0)} moto {n.get('motorcycle', 0)} bus {n.get('bus', 0)} " \
              f"truck {n.get('truck', 0)} ppl {n.get('person', 0)}"
        d.rectangle([0, 0, im.width, 12], fill="black")
        d.text((2, 0), txt, fill="yellow")
    return im


def grid(images, ncols, out, cell=(352, 288)):
    if not images:
        print("skip", out.name, "(no frames)"); return
    rows = (len(images) + ncols - 1) // ncols
    sheet = Image.new("RGB", (cell[0] * ncols, cell[1] * rows), "white")
    for k, im in enumerate(images):
        sheet.paste(im.resize(cell), ((k % ncols) * cell[0], (k // ncols) * cell[1]))
    sheet.save(out, quality=90)
    print("saved", out)


def detections_examples(imgs, det, taxis, n=8):
    have = imgs.loc[imgs.index.isin(det.image_id.unique())]
    picks = []
    for cond in [have.hour.isin([7, 8]), have.hour == 12, have.hour.isin([17, 18]),
                 (have.date == "2026-08-29") & have.hour.between(13, 15), have.hour >= 19]:
        pool = have[cond]
        if len(pool):
            # prefer busy frames so the boxes are visible
            busy = det[det.image_id.isin(pool.index)].groupby("image_id").size().sort_values()
            picks += list(busy.tail(30).sample(min(2, len(busy)), random_state=1).index)
    grid([draw_boxes(i, imgs, det, taxis) for i in picks[:n]], 4, FIG / "detections_examples.jpg")


def camera_day(cam, imgs, det, taxis):
    cam_rows = imgs[(imgs.camera_id == cam) & imgs.index.isin(det.image_id)]
    if cam_rows.empty:
        print(f"skip camera {cam} (no detections)"); return
    date = cam_rows.date.value_counts().idxmax()          # the day with most frames
    day = cam_rows[cam_rows.date == date]
    picks = [day[day.hour == h].index[0] for h in [7, 9, 12, 15, 17, 19] if (day.hour == h).any()]
    grid([draw_boxes(i, imgs, det, taxis) for i in picks], 3, FIG / f"camera_{cam}_day.jpg")


def data_quality_examples(imgs):
    ims, caps = [], []
    blank = imgs[imgs.is_blank]
    if len(blank):
        ims.append(Image.open(IMG_DIR / blank.iloc[0].path).convert("RGB")); caps.append("blank frame (07-08 h)")
    for cam, cap in [(212, "on-screen clock: 1970"), (556, "on-screen clock: May")]:
        rows = imgs[(imgs.camera_id == cam) & imgs.usable]
        if len(rows):
            ims.append(Image.open(IMG_DIR / rows.iloc[len(rows) // 2].path).convert("RGB")); caps.append(cap)
    dark = imgs[imgs.is_dark & imgs.usable]
    if len(dark):
        ims.append(Image.open(IMG_DIR / dark.iloc[len(dark) // 2].path).convert("RGB")); caps.append("night: colours unusable")
    out = []
    for im, c in zip(ims, caps):
        im = im.resize((352, 288)); d = ImageDraw.Draw(im)
        d.rectangle([0, 270, 352, 288], fill="black"); d.text((4, 273), c, fill="yellow")
        out.append(im)
    grid(out, len(out), FIG / "data_quality_examples.jpg")


def missing_heatmap():
    cov = pd.read_parquet(SILVER / "coverage.parquet")
    m = cov.groupby(["date", "hour"]).missing.sum().unstack()
    fig, ax = plt.subplots(figsize=(9, 3.6))
    im = ax.imshow(m.values, cmap="Reds", aspect="auto")
    ax.set_xticks(range(len(m.columns)), [f"{h:02d}" for h in m.columns])
    ax.set_yticks(range(len(m.index)), [pd.Timestamp(d).strftime("%a %d %b") for d in m.index])
    ax.set_xlabel("hour"); ax.set_title("Missing frames per hour (all 100 cameras, expected 600/h)")
    fig.colorbar(im, ax=ax, label="missing frames"); fig.tight_layout()
    fig.savefig(FIG / "missing_heatmap.png", dpi=160); plt.close(fig)
    print("saved", FIG / "missing_heatmap.png")


def taxi_gallery(imgs, taxis, n=40):
    if taxis is None:
        print("skip taxi_gallery (run taxi.py first)"); return
    t = taxis[taxis.is_taxi]
    t = t.sample(min(n, len(t)), random_state=0)   # random, not top-confidence: an honest look
    crops = []
    for r in t.itertuples():
        im = Image.open(IMG_DIR / imgs.at[r.image_id, "path"]).convert("RGB")
        crops.append(im.crop((int(r.x1), int(r.y1), int(r.x2), int(r.y2))))
    grid(crops, 10, FIG / "taxi_gallery.jpg", cell=(96, 96))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--camera", type=int)
    args = ap.parse_args()
    imgs, det, taxis = _load()
    detections_examples(imgs, det, taxis)
    data_quality_examples(imgs)
    missing_heatmap()
    taxi_gallery(imgs, taxis)
    if args.camera:
        camera_day(args.camera, imgs, det, taxis)


if __name__ == "__main__":
    main()
