import pydeck as pdk
import streamlit as st
from shared import GOLD, RAW, gold, read, scores, slot_picker

st.title("Taxi Gap Map")
df = scores(slot_picker()).dropna(subset=["lat", "lon"]).copy()
all_scores = gold("gap_scores")
clusters_path = GOLD / "camera_clusters.csv"
if clusters_path.is_file():
    df = df.merge(read(clusters_path)[["camera_id", "cluster_name"]], on="camera_id", how="left")
    options = sorted(df.cluster_name.dropna().unique())
    pick = st.multiselect("รูปแบบรถรายชั่วโมง (จัดกลุ่มด้วย KMeans)", options, default=options)
    df = df[df.cluster_name.isin(pick) | df.cluster_name.isna()]
else:
    df["cluster_name"] = None


def scale(values, reference):
    lo, hi = reference.min(), reference.max()
    if hi > lo:
        return ((values-lo)/(hi-lo)).clip(0, 1).fillna(.5)
    return values * 0 + .5


# A common scale makes both time slots visually comparable, including negative scores.
gap = scale(df.gap, all_scores.gap)
df["color"] = [[int(181 + 49*t), int(211 - 155*t), int(52 + 10*t), 205] for t in gap]
df["radius"] = (45 + 155 * scale(df.demand, all_scores.demand)).fillna(45)
df["label"] = df.name
df["detail"] = [f"แท็กซี่ {r.taxi_rate:.3f} คัน/ภาพ · demand {r.demand:.2f} · gap {r.gap:.2f}"
                + (" · ข้อมูลน้อย" if r.insufficient_data else "")
                + (f" · {r.cluster_name}" if isinstance(r.cluster_name, str) else "") for r in df.itertuples()]
layers = [pdk.Layer("ScatterplotLayer", data=df[["lon", "lat", "color", "radius", "label", "detail"]],
                    get_position=["lon", "lat"], get_fill_color="color", get_radius="radius",
                    radius_min_pixels=4, pickable=True)]
poi_path = RAW / "osm_poi.csv"
show_stands = st.checkbox("แสดงจุดจอดแท็กซี่จาก OpenStreetMap", disabled=not poi_path.exists())
if show_stands and poi_path.exists():
    stands = read(poi_path).query("category == 'taxi_stand'").copy()
    stands["label"] = stands.name.fillna("จุดจอดแท็กซี่")
    stands["detail"] = "จุดจอดแท็กซี่ · OpenStreetMap"
    layers.append(pdk.Layer("ScatterplotLayer", data=stands[["lat", "lon", "label", "detail"]],
                            get_position=["lon", "lat"], get_radius=24, radius_min_pixels=3,
                            get_fill_color=[45, 75, 155], pickable=True))
st.pydeck_chart(pdk.Deck(layers=layers, map_provider="carto", map_style="light",
    initial_view_state=pdk.ViewState(latitude=13.756, longitude=100.51, zoom=10.7),
    tooltip={"text": "{label}\n{detail}"}))
st.caption("เขียวเหลือง → แดง = gap ต่ำ → สูง · วงใหญ่ = demand สูง · น้ำเงิน = จุดจอดแท็กซี่")
st.subheader("10 จุดน่ารอรับที่มีข้อมูลเพียงพอ")
top = df.loc[~df.insufficient_data].nsmallest(10, "rank")
st.dataframe(top[["rank", "camera_id", "name", "taxi_rate", "demand", "gap", "cluster_name"]],
             hide_index=True, column_config={"taxi_rate": "แท็กซี่ (คัน/ภาพ)", "gap": "Gap (คะแนน)",
                                             "demand": "Demand (คะแนน)", "cluster_name": "รูปแบบรถ"})
