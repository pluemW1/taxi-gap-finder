from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
GOLD = ROOT / "data/gold"
SILVER = ROOT / "data/silver"
PINK = "#E64C8C"
LIME = "#B5D334"
FEATURES = {
    "n_station": "สถานีรถไฟ", "n_mall": "ห้างสรรพสินค้า", "n_hospital": "โรงพยาบาล",
    "n_hotel": "โรงแรม", "n_office": "สำนักงาน", "n_busstop": "ป้ายรถเมล์",
    "n_taxistand": "จุดจอดแท็กซี่", "dist_station_m": "ระยะถึงสถานีใกล้สุด",
}
SLOTS = {"morning": "เช้า 07–11 น.", "afternoon": "บ่าย 12–17 น."}


@st.cache_data(show_spinner=False)
def _load(path, modified_ns, size):
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    if "camera_id" in df:
        df["camera_id"] = df["camera_id"].astype(str)
    return df


def read(path):
    stat = path.stat()
    return _load(path, stat.st_mtime_ns, stat.st_size)


def gold(name):
    return read(GOLD / f"{name}.parquet")


def slot_picker():
    return st.radio("ช่วงเวลา", list(SLOTS), format_func=SLOTS.get, horizontal=True)


def scores(slot):
    df = gold("gap_scores").query("slot == @slot")
    return df.merge(gold("camera_features"), on="camera_id", validate="one_to_one")


def scatter(df, feature):
    unit = "เมตร" if feature == "dist_station_m" else "แห่งในรัศมี 500 ม."
    label = f"{FEATURES[feature]} ({unit})"
    fig = go.Figure(go.Scatter(
        x=df[feature], y=df["taxi_rate"], text=df["name"], mode="markers",
        marker=dict(color=PINK, opacity=.65, size=9),
        hovertemplate="%{text}<br>%{x} " + unit + "<br>%{y:.3f} คัน/ภาพ<extra></extra>",
    ))
    fig.update_layout(title=f"อัตราแท็กซี่กับ{FEATURES[feature]}", xaxis_title=label,
                      yaxis_title="แท็กซี่ (คัน/ภาพ)")
    st.plotly_chart(fig, width="stretch")


def distances(poi, lat, lon):
    y, x = np.radians(poi.lat), np.radians(poi.lon)
    y0, x0 = np.radians([lat, lon])
    h = np.sin((y-y0)/2)**2 + np.cos(y)*np.cos(y0)*np.sin((x-x0)/2)**2
    return 6371000 * 2 * np.arcsin(np.sqrt(h.clip(0, 1)))


def station_lines(station_names, wiki):
    """Suggest a line only for a unique exact or unambiguous close station name."""
    from difflib import SequenceMatcher
    import re
    import unicodedata

    def normalize(value):
        value = unicodedata.normalize("NFKC", str(value)).casefold()
        value = re.sub(r"^สถานี(?:รถไฟฟ้า|รถไฟ)?|\bstation$", "", value)
        return "".join(value.split())

    lookup = {}
    for _, station in wiki.dropna(subset=["Line(s)"]).iterrows():
        for lang in ("English", "Thai"):
            if pd.notna(station[lang]):
                key = normalize(station[lang])
                lookup.setdefault(key, set()).add(station["Line(s)"])

    matches = {}
    for name in station_names.dropna().unique():
        key = normalize(name)
        if not key:
            continue
        label = ""
        if key not in lookup:
            options = sorted(((SequenceMatcher(None, key, k).ratio(), k) for k in lookup),
                             reverse=True)
            if len(options) < 2 or options[0][0] < .93 or options[0][0] - options[1][0] < .06:
                continue
            key = options[0][1]
            label = " (ชื่อใกล้เคียง)"
        if len(lookup[key]) == 1:
            matches[name] = next(iter(lookup[key])) + label
    return matches


def taxi_complaints():
    """Traffy Fondue tickets tagged as taxi-related (scrape/traffy.py), with phone numbers masked."""
    path = RAW / "traffy.csv"
    if not path.is_file():
        return None
    t = read(path)
    flag = t["is_taxi_related"].astype(str).str.lower().isin(["true", "1"])
    t = t[flag].dropna(subset=["lat", "lon"]).copy()
    text = t["description"].fillna("").astype(str)
    text = text.str.replace(r"\+?\d[\d\-\s]{7,}\d", "[ตัดเบอร์โทร]", regex=True)
    text = text.str.replace("**", "", regex=False).str.replace(r"\s+", " ", regex=True).str.strip()
    t["short"] = text.where(text.str.len() <= 90, text.str.slice(0, 90) + "…")
    t["date"] = t["ts_local"].astype(str).str.slice(0, 10)
    t["cats"] = t["categories"].fillna("").astype(str).str.replace("|", " · ", regex=False)
    return t
