"""Score YOLO against the manual counts (data/validation/counts_set*.csv, all merged).

For each class group and condition (day / dense / rain / night):
  precision = correct boxes / YOLO boxes           (correct = YOLO boxes - boxes marked wrong)
  recall    = correct boxes / objects counted by hand
  bias      = mean(YOLO count - manual count) per frame
Output: reports/yolo_validation.json, reports/figures/yolo_validation.png
"""
import json

import matplotlib
import pandas as pd

from config import DATA, ROOT

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

VAL = DATA / "validation"
GROUPS = {"four_plus": ["car", "truck", "bus"], "two_wheel": ["motorcycle"], "persons": ["person"]}


def main():
    man = pd.read_csv(VAL / "manifest.csv")
    boxes = pd.read_csv(VAL / "boxes.csv")
    files = sorted(VAL.glob("counts*.csv"))
    if not files:
        raise SystemExit("no counts yet: data/validation/counts_set*.csv")
    cnt = pd.concat([pd.read_csv(f, dtype={"false_ids": str}) for f in files]) \
            .fillna({"false_ids": ""}).drop_duplicates("sample_id", keep="last")
    print("count files:", [f.name for f in files])
    df = man.merge(cnt, on="sample_id")
    df = df[df.unsure == 0]
    print(f"frames counted: {len(cnt)} | used (not unsure): {len(df)}")

    # number of wrong boxes per frame and group
    for g, classes in GROUPS.items():
        wrong = []
        for r in df.itertuples():
            ids = {int(x) for x in str(r.false_ids).split(",") if x.strip().isdigit()}
            b = boxes[(boxes.sample_id == r.sample_id) & boxes.box_id.isin(ids)]
            wrong.append(int(b.cls.isin(classes).sum()))
        df[f"false_{g}"] = wrong

    res = {}
    for stratum, s in list(df.groupby("stratum")) + [("all", df)]:
        res[stratum] = {"frames": int(len(s))}
        for g in GROUPS:
            yolo, manual, false = s[f"yolo_{g}"].sum(), s[f"manual_{g}"].sum(), s[f"false_{g}"].sum()
            tp = yolo - false
            res[stratum][g] = {
                "yolo": int(yolo), "manual": int(manual), "false": int(false),
                "precision": round(tp / yolo, 3) if yolo else None,
                "recall": round(min(1.0, tp / manual), 3) if manual else None,
                "bias_per_frame": round(float((s[f"yolo_{g}"] - s[f"manual_{g}"]).mean()), 2),
            }
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "yolo_validation.json").write_text(json.dumps(res, indent=2))

    table = pd.DataFrame({(st, g): {"precision": v[g]["precision"], "recall": v[g]["recall"]}
                          for st, v in res.items() for g in GROUPS}).T
    print(table.to_string())

    order = [s for s in ["day", "dense", "rain", "night", "all"] if s in res]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
    for ax, g in zip(axes, GROUPS):
        rec = [res[s][g]["recall"] or 0 for s in order]
        pre = [res[s][g]["precision"] or 0 for s in order]
        x = range(len(order))
        ax.bar([i - 0.2 for i in x], rec, 0.4, label="recall", color="#B5D334")
        ax.bar([i + 0.2 for i in x], pre, 0.4, label="precision", color="#E64C8C")
        ax.set_xticks(list(x), order); ax.set_title(g.replace("_", " ")); ax.set_ylim(0, 1.05)
    axes[0].set_ylabel("share"); axes[0].legend(loc="lower left")
    fig.suptitle(f"YOLO11n vs manual counts ({len(df)} frames)")
    fig.tight_layout()
    out = ROOT / "reports" / "figures" / "yolo_validation.png"
    fig.savefig(out, dpi=160); plt.close(fig)
    print("saved", out)


if __name__ == "__main__":
    main()
