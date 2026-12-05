"""Stage 4 - Aggregate image-level results to camera x date x hour.

Input : data/silver/images_clean.parquet, image_counts.parquet, taxi_crops.parquet
Output: data/gold/camera_hour.parquet
        camera_id, date, hour, is_weekend,
        n_frames        usable frames (YOLO ran on them)
        n_frames_color  frames bright enough to judge taxi colour  <- use this for taxi_rate
        cars, vehicles, persons   summed YOLO counts
        taxis           cars classified as taxi (only from n_frames_color frames) = taxis_yg + taxis_pink
        taxis_yg        yellow-green taxis (classifier precision ~1.00 in CV)  <- robustness check
        taxis_pink      pink taxis (precision ~0.78: red private cars get confused)
        cars_croppable  cars big/sure enough to judge (>= 400 px2, conf >= 0.35, daylight)
                        -> taxis / cars_croppable = taxi share, independent of camera zoom
        is_mock = False
Also writes the Data Quality tables (small, committed to git):
        data/gold/quality_hourly.parquet   date x hour: frames expected / received / blank
        data/gold/camera_quality.parquet   per camera: received, missing, blank, dark, usable
        data/gold/quality_summary.json, data/gold/taxi_model_report.json  (copies)
"""
import shutil

import pandas as pd

from config import GOLD, SILVER


def main():
    imgs = pd.read_parquet(SILVER / "images_clean.parquet")
    counts = pd.read_parquet(SILVER / "image_counts.parquet")
    taxis = pd.read_parquet(SILVER / "taxi_crops.parquet")

    per_img = imgs[imgs.usable][["image_id", "camera_id", "date", "hour", "is_weekend", "usable_color"]] \
        .merge(counts[["image_id", "cars", "vehicles", "persons"]], on="image_id", how="inner")  # frames YOLO saw
    t = taxis[taxis.is_taxi]
    # every image that has at least one croppable car (not only images with a taxi)
    n_taxi = pd.DataFrame({
        "cars_croppable": taxis.groupby("image_id").size(),
        "taxis": t.groupby("image_id").size(),
        "taxis_yg": t[t.taxi_class == "taxi_yellow_green"].groupby("image_id").size(),
        "taxis_pink": t[t.taxi_class == "taxi_pink"].groupby("image_id").size(),
    })
    per_img = per_img.merge(n_taxi, left_on="image_id", right_index=True, how="left") \
                     .fillna({"taxis": 0, "taxis_yg": 0, "taxis_pink": 0, "cars_croppable": 0})

    ch = (per_img.groupby(["camera_id", "date", "hour", "is_weekend"])
                 .agg(n_frames=("image_id", "size"), n_frames_color=("usable_color", "sum"),
                      cars=("cars", "sum"), vehicles=("vehicles", "sum"),
                      persons=("persons", "sum"), taxis=("taxis", "sum"),
                      taxis_yg=("taxis_yg", "sum"), taxis_pink=("taxis_pink", "sum"),
                      cars_croppable=("cars_croppable", "sum"))
                 .reset_index())
    for c in ["n_frames", "n_frames_color", "cars", "vehicles", "persons", "taxis", "taxis_yg", "taxis_pink",
              "cars_croppable"]:
        ch[c] = ch[c].astype(int)
    ch["is_mock"] = False
    ch.to_parquet(GOLD / "camera_hour.parquet", index=False)

    quality_tables(imgs)

    day = ch[ch.hour.between(7, 17)]
    print(f"camera_hour: {len(ch):,} rows, {ch.camera_id.nunique()} cameras")
    print(f"taxis total: {ch.taxis.sum():,} | taxis per colour frame (07-17): "
          f"{day.taxis.sum() / max(1, day.n_frames_color.sum()):.3f}")
    print(f"persons per frame (07-17): {day.persons.sum() / max(1, day.n_frames.sum()):.2f}")
    print(f"taxi share of croppable cars (07-17): {day.taxis.sum() / max(1, day.cars_croppable.sum()):.3f} "
          f"({day.cars_croppable.sum():,} cars)")


def quality_tables(imgs):
    cov = pd.read_parquet(SILVER / "coverage.parquet")
    blank = imgs[imgs.is_blank].groupby(["date", "hour"]).size().rename("blank")
    qh = (cov.groupby(["date", "hour"])[["expected", "n_images", "missing"]].sum()
             .join(blank).fillna({"blank": 0}).reset_index()
             .rename(columns={"n_images": "received"}))
    qh[["expected", "received", "missing", "blank"]] = qh[["expected", "received", "missing", "blank"]].astype(int)
    qh.to_parquet(GOLD / "quality_hourly.parquet", index=False)

    cq = imgs.groupby("camera_id").agg(received=("image_id", "size"), blank=("is_blank", "sum"),
                                       dark=("is_dark", "sum"), usable=("usable", "sum"),
                                       usable_color=("usable_color", "sum"))
    cq = cq.join(cov.groupby("camera_id")[["expected", "missing"]].sum().astype(int)).reset_index()
    cq.to_parquet(GOLD / "camera_quality.parquet", index=False)
    for name in ["quality_summary.json", "taxi_model_report.json"]:
        if (SILVER / name).exists():
            shutil.copy(SILVER / name, GOLD / name)
    print(f"quality tables: {len(qh)} date-hours, {len(cq)} cameras")


if __name__ == "__main__":
    main()
