"""Stage 3b - Taxi classifier (two stages).

Stage 1 (cheap, all 94k car crops): colour pre-filter -> only "colourful" cars
         (share of saturated pixels >= 0.12) can be taxis. Plain cars = not taxi.
Stage 2 (candidates + labelled crops): CLIP ViT-B/32 image embedding + colour features
         -> multinomial logistic regression trained on our hand labels.

Input : data/silver/car_crops.parquet, data/label/manifest.csv, data/label/labels_set*.csv
Output: data/silver/taxi_crops.parquet          every car crop + taxi_prob, is_taxi, taxi_class
        data/silver/taxi_cv_predictions.csv     5-fold out-of-fold predictions (for C)
        data/silver/taxi_model_report.json      precision / recall / F1, pre-filter recall

Usage:  python src/taxi.py
"""
import json

import numpy as np
import open_clip
import pandas as pd
import torch
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from tqdm import tqdm

from config import DATA, IMG_DIR, SILVER

LABEL_DIR = DATA / "label"
TAXI_CLASSES = ["taxi_yellow_green", "taxi_pink", "taxi_other"]
COUNTED = ["taxi_yellow_green", "taxi_pink"]   # taxi_other is too rare (15 labels) to be reliable
THRESHOLD = 0.5
# Pre-filter for this stage. make_crops.py used 0.12 to build the label sample, but the labels
# showed 5 of 132 taxis below 0.12 (most between 0.04 and 0.09) -> score everything >= 0.04.
CAND_FRAC = 0.04
# Hue sanity rule (ranges taken from our labelled taxis: yellow-green p2-p90 = 44-70 deg,
# pink p10-p98 = 330-348 deg). Removes blue/purple/white cars the model is over-confident on.
YG_HUE, PINK_HUE, PINK_MIN_FRAC = (35, 110), (295, 355), 0.12


def hue_ok(df, is_yg):
    yg = df["hue_med"].between(*YG_HUE)
    pink = df["hue_med"].between(*PINK_HUE) & (df["col_frac"] >= PINK_MIN_FRAC)
    return np.where(is_yg, yg, pink)
COLOUR_COLS = ["col_frac", "hue_med", "val_mean"] + [f"hue_h{i:02d}" for i in range(12)]


def load_labels():
    files = sorted(LABEL_DIR.glob("labels_set*.csv"))
    if not files:
        raise SystemExit("no labels yet: data/label/labels_set*.csv not found")
    lab = pd.concat([pd.read_csv(f) for f in files]).drop_duplicates("crop_id", keep="last")
    man = pd.read_csv(LABEL_DIR / "manifest.csv")
    lab = man.merge(lab[["crop_id", "label"]], on="crop_id")
    print(f"labels: {len(lab)} from {len(files)} file(s)\n{lab.label.value_counts().to_string()}")
    if len(lab) < 200:
        print("WARNING: fewer than 200 labels - results will be shaky")
    return lab[lab.label != "unclear"].copy()


def clip_embeddings(crops: pd.DataFrame, imgs: pd.DataFrame, batch=256):
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
    model = model.to(device).eval()
    out, buf, ids = {}, [], []

    def flush():
        with torch.no_grad():
            x = torch.stack(buf).to(device)
            f = model.encode_image(x)
            f = (f / f.norm(dim=-1, keepdim=True)).float().cpu().numpy()
        out.update(zip(ids, f))
        buf.clear(); ids.clear()

    for iid, g in tqdm(crops.groupby("image_id"), desc=f"CLIP ({device})"):
        im = Image.open(IMG_DIR / imgs.at[iid, "path"]).convert("RGB")
        for r in g.itertuples():
            w, h = r.x2 - r.x1, r.y2 - r.y1
            box = (max(0, r.x1 - .1 * w), max(0, r.y1 - .1 * h), min(im.width, r.x2 + .1 * w), min(im.height, r.y2 + .1 * h))
            buf.append(preprocess(im.crop(tuple(int(v) for v in box))))
            ids.append(r.crop_id)
            if len(buf) == batch:
                flush()
    if buf:
        flush()
    return np.stack([out[c] for c in crops.crop_id])


def features(df, emb):
    col = df[COLOUR_COLS].to_numpy(dtype=np.float32)
    return np.hstack([emb, col])


def main():
    crops = pd.read_parquet(SILVER / "car_crops.parquet")
    crops["candidate"] = crops["col_frac"] >= CAND_FRAC
    imgs = pd.read_parquet(SILVER / "images_clean.parquet").set_index("image_id")
    lab = load_labels()

    # target: 4 classes; merge a taxi colour with < 5 examples into taxi_other
    lab["y"] = lab["label"]
    for c in ["taxi_yellow_green", "taxi_pink"]:
        if (lab.y == c).sum() < 5:
            lab.loc[lab.y == c, "y"] = "taxi_other"
    lab["is_taxi_true"] = lab.y.str.startswith("taxi")

    # pre-filter recall: how many labelled taxis are NOT colourful (would be dropped by stage 1)
    lab = lab.drop(columns=[c for c in COLOUR_COLS if c in lab.columns]) \
             .merge(crops[["crop_id", "candidate"] + COLOUR_COLS], on="crop_id", how="left")
    lost = lab[lab.is_taxi_true & ~lab.candidate.astype(bool)]
    plain = lab[lab.stratum == "plain"]

    # embeddings for labelled crops + all candidates
    need = crops[crops.candidate | crops.crop_id.isin(lab.crop_id)].reset_index(drop=True)
    print(f"computing CLIP for {len(need):,} crops")
    emb = clip_embeddings(need, imgs)
    emb_of = dict(zip(need.crop_id, emb))

    X = features(lab, np.stack([emb_of[c] for c in lab.crop_id]))
    y = lab["y"].to_numpy()
    clf = make_pipeline(StandardScaler(), LogisticRegression(C=0.5, max_iter=3000, class_weight="balanced"))
    n_splits = int(min(5, pd.Series(y).value_counts().min()))
    cv = StratifiedKFold(n_splits=max(2, n_splits), shuffle=True, random_state=0)
    proba = cross_val_predict(clf, X, y, cv=cv, method="predict_proba")
    classes = np.unique(y)
    p_taxi = 1 - proba[:, list(classes).index("not_taxi")]
    pred_cls = np.where(p_taxi >= THRESHOLD,
                        classes[np.argmax(np.where(classes == "not_taxi", -1, proba), axis=1)], "not_taxi")
    p_counted = sum(proba[:, list(classes).index(c)] for c in COUNTED if c in classes)
    p_yg = proba[:, list(classes).index("taxi_yellow_green")] if "taxi_yellow_green" in classes else 0
    p_pk = proba[:, list(classes).index("taxi_pink")] if "taxi_pink" in classes else 0
    lab["label_pred"], lab["prob_taxi"], lab["prob_counted"] = pred_cls, p_taxi.round(4), p_counted.round(4)
    lab["counted_pred"] = (p_counted >= THRESHOLD) & hue_ok(lab, np.asarray(p_yg >= p_pk))

    # metrics: unweighted (on the labelled sample) and re-weighted to the population
    t, p = lab.is_taxi_true.to_numpy(), lab.label_pred.str.startswith("taxi").to_numpy()
    pr, rc, f1, _ = precision_recall_fscore_support(t, p, average="binary")
    prw, rcw, f1w, _ = precision_recall_fscore_support(t, p, average="binary", sample_weight=lab.sample_weight)
    tc, pc_ = lab.y.isin(COUNTED).to_numpy(), lab.counted_pred.to_numpy()
    prc, rcc, f1c, _ = precision_recall_fscore_support(tc, pc_, average="binary")
    report = {
        "counted_taxis_yellow_green_pink_with_hue_rule": {"precision": round(prc, 3), "recall": round(rcc, 3), "f1": round(f1c, 3)},
        "n_labels_used": int(len(lab)),
        "label_counts": lab.y.value_counts().to_dict(),
        "binary_taxi": {"precision": round(pr, 3), "recall": round(rc, 3), "f1": round(f1, 3)},
        "binary_taxi_population_weighted": {"precision": round(prw, 3), "recall": round(rcw, 3), "f1": round(f1w, 3)},
        "prefilter": {"labelled_taxis": int(t.sum()), "taxis_lost_by_colour_filter": int(len(lost)),
                      "plain_crops_labelled": int(len(plain)),
                      "taxis_found_among_plain": int(plain.label.str.startswith("taxi").sum())},
        "confusion_matrix": {"labels": list(classes),
                             "matrix": confusion_matrix(lab.y, lab.label_pred, labels=classes).tolist()},
        "per_class": classification_report(lab.y, lab.label_pred, output_dict=True, zero_division=0),
    }
    (SILVER / "taxi_model_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ["binary_taxi", "binary_taxi_population_weighted",
                                               "counted_taxis_yellow_green_pink_with_hue_rule", "prefilter"]}, indent=2))

    cvp = lab[["crop_id", "y", "label_pred", "prob_taxi", "prob_counted", "counted_pred", "stratum", "sample_weight", "camera_id"]] \
        .rename(columns={"y": "label_true"})
    cvp["crop_path"] = "data/label/crops/" + cvp.crop_id + ".jpg"
    cvp.to_csv(SILVER / "taxi_cv_predictions.csv", index=False)

    # final model on all labels -> score every candidate; plain cars are "not taxi"
    clf.fit(X, y)
    cand = crops[crops.candidate].reset_index(drop=True)
    Xc = features(cand, np.stack([emb_of[c] for c in cand.crop_id]))
    pc = clf.predict_proba(Xc)
    cls = clf.classes_
    p_any = 1 - pc[:, list(cls).index("not_taxi")]
    cand["taxi_prob"] = sum(pc[:, list(cls).index(c)] for c in COUNTED if c in cls)
    is_yg = pc[:, list(cls).index("taxi_yellow_green")] >= pc[:, list(cls).index("taxi_pink")]
    cand["hue_ok"] = hue_ok(cand, is_yg)
    best = cls[np.argmax(np.where(cls == "not_taxi", -1, pc), axis=1)]
    cand["taxi_class"] = np.where(p_any >= THRESHOLD, best, None)

    out = crops.drop(columns=[c for c in crops.columns if c.startswith("hue_h")]) \
        .merge(cand[["crop_id", "taxi_prob", "taxi_class"]], on="crop_id", how="left")
    out["taxi_prob"] = out["taxi_prob"].fillna(0.0)
    out = out.merge(cand[["crop_id", "hue_ok"]], on="crop_id", how="left")
    out["hue_ok"] = out["hue_ok"].fillna(False).astype(bool)
    removed = ((out.taxi_prob >= THRESHOLD) & ~out.hue_ok).sum()
    out["is_taxi"] = (out["taxi_prob"] >= THRESHOLD) & out["hue_ok"]   # yellow-green or pink taxi
    out.loc[out.is_taxi, "taxi_class"] = np.where(
        out.loc[out.is_taxi, "hue_med"].between(*YG_HUE), "taxi_yellow_green", "taxi_pink")
    out["is_taxi_other"] = out["taxi_class"].eq("taxi_other") & ~out["is_taxi"]
    out.to_parquet(SILVER / "taxi_crops.parquet", index=False)
    print(f"taxis found: {out.is_taxi.sum():,} of {len(out):,} car crops ({out.is_taxi.mean():.1%})")
    print(out[out.is_taxi].taxi_class.value_counts().to_string())
    print(f"(other-colour taxis kept aside, not counted: {out.is_taxi_other.sum():,})")
    print(f"(removed by hue sanity rule: {removed:,})")


if __name__ == "__main__":
    main()
