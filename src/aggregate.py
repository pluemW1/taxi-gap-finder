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
        is_mock = False
"""
import pandas as pd

from config import GOLD, SILVER


def main():
    imgs = pd.read_parquet(SILVER / "images_clean.parquet")
    counts = pd.read_parquet(SILVER / "image_counts.parquet")
    taxis = pd.read_parquet(SILVER / "taxi_crops.parquet")

    per_img = imgs[imgs.usable][["image_id", "camera_id", "date", "hour", "is_weekend", "usable_color"]] \
        .merge(counts[["image_id", "cars", "vehicles", "persons"]], on="image_id", how="inner")  # frames YOLO saw
    t = taxis[taxis.is_taxi]
    n_taxi = pd.DataFrame({
        "taxis": t.groupby("image_id").size(),
        "taxis_yg": t[t.taxi_class == "taxi_yellow_green"].groupby("image_id").size(),
        "taxis_pink": t[t.taxi_class == "taxi_pink"].groupby("image_id").size(),
    })
    per_img = per_img.merge(n_taxi, left_on="image_id", right_index=True, how="left") \
                     .fillna({"taxis": 0, "taxis_yg": 0, "taxis_pink": 0})

    ch = (per_img.groupby(["camera_id", "date", "hour", "is_weekend"])
                 .agg(n_frames=("image_id", "size"), n_frames_color=("usable_color", "sum"),
                      cars=("cars", "sum"), vehicles=("vehicles", "sum"),
                      persons=("persons", "sum"), taxis=("taxis", "sum"),
                      taxis_yg=("taxis_yg", "sum"), taxis_pink=("taxis_pink", "sum"))
                 .reset_index())
    for c in ["n_frames", "n_frames_color", "cars", "vehicles", "persons", "taxis", "taxis_yg", "taxis_pink"]:
        ch[c] = ch[c].astype(int)
    ch["is_mock"] = False
    ch.to_parquet(GOLD / "camera_hour.parquet", index=False)

    day = ch[ch.hour.between(7, 17)]
    print(f"camera_hour: {len(ch):,} rows, {ch.camera_id.nunique()} cameras")
    print(f"taxis total: {ch.taxis.sum():,} | taxis per colour frame (07-17): "
          f"{day.taxis.sum() / max(1, day.n_frames_color.sum()):.3f}")
    print(f"persons per frame (07-17): {day.persons.sum() / max(1, day.n_frames.sum()):.2f}")


if __name__ == "__main__":
    main()
