import plotly.graph_objects as go
import pydeck as pdk
import streamlit as st
from shared import GOLD, RAW, gold, read, scores, slot_picker, taxi_complaints

st.title("Taxi Gap Map")
st.write("จุดไหนคนน่าจะต้องการแท็กซี่ แต่แท็กซี่ผ่านน้อย · ยิ่งแดงยิ่งขาด")
slot = slot_picker()
df = scores(slot).dropna(subset=["lat", "lon"]).copy()

clusters_path = GOLD / "camera_clusters.csv"
if clusters_path.is_file():
    df = df.merge(read(clusters_path)[["camera_id", "cluster_name"]], on="camera_id", how="left")
    options = sorted(df.cluster_name.dropna().unique())
    pick = st.multiselect("กรองตามรูปแบบรถรายชั่วโมง (KMeans)", options, default=options)
    df = df[df.cluster_name.isin(pick) | df.cluster_name.isna()]
cons_path = GOLD / "gap_consensus.csv"
if cons_path.is_file():
    cons = read(cons_path).query("slot == @slot")
    df = df.merge(cons[["camera_id", "n_top10", "n_rankings"]], on="camera_id", how="left")
    df["all_methods"] = df.n_top10.eq(df.n_rankings)
else:
    df["all_methods"] = False

# ---- four plain categories instead of a colour gradient -------------------------------------
GROUPS = {  # label, colour, radius (m)
    "top": ("🔴 แท็กซี่ขาดมาก (10 อันดับแรก)", [220, 38, 38, 230], 260),
    "short": ("🟠 แท็กซี่ค่อนข้างขาด", [245, 158, 11, 210], 150),
    "ok": ("🟢 แท็กซี่พอ", [34, 160, 90, 190], 120),
    "na": ("⚪ ข้อมูลไม่พอ", [150, 150, 150, 160], 110),
}


def group(r):
    if r.insufficient_data or r.gap != r.gap:
        return "na"
    if r["rank"] <= 10:
        return "top"
    return "short" if r.gap > 0 else "ok"


df["group"] = df.apply(group, axis=1)
df["color"] = df.group.map(lambda g: GROUPS[g][1])
df["radius"] = df.group.map(lambda g: GROUPS[g][2])
city = df.loc[df.group != "na", "taxi_rate"].median()
demand_level = df.demand.rank(pct=True).map(lambda p: "สูง" if p >= 2 / 3 else ("กลาง" if p >= 1 / 3 else "ต่ำ"))
df["label"] = df.name
df["detail"] = [
    ("ข้อมูลไม่พอ" if r.group == "na" else
     f"อันดับ {int(r['rank'])} · แท็กซี่ผ่าน {r.taxi_rate:.2f} คัน/ภาพ (กลางเมือง {city:.2f}) · ความต้องการ{lvl}")
    + (" · ✓ ติดทุกวิธีวัด" if r.all_methods else "")
    for (_, r), lvl in zip(df.iterrows(), demand_level)]

layers = [pdk.Layer("ScatterplotLayer", data=df[["lon", "lat", "color", "radius", "label", "detail"]],
                    get_position=["lon", "lat"], get_fill_color="color", get_radius="radius",
                    radius_min_pixels=4, stroked=True, get_line_color=[255, 255, 255],
                    line_width_min_pixels=1, pickable=True)]

c1, c2, c3, c4 = st.columns(4)
complaints = taxi_complaints()
zones_path, poi_path = GOLD / "gap_zones.csv", RAW / "osm_poi.csv"
show_zones = c1.checkbox("วงย่านที่ขาดต่อเนื่อง (DBSCAN)", value=zones_path.is_file(), disabled=not zones_path.is_file())
show_heat = c2.checkbox("ความหนาแน่นแท็กซี่ (KDE)")
show_stands = c3.checkbox("จุดจอดแท็กซี่ (OSM)", disabled=not poi_path.exists())
show_traffy = c4.checkbox("ร้องเรียนเรื่องแท็กซี่ (Traffy)", disabled=complaints is None or complaints.empty)
if show_heat:
    layers.insert(0, pdk.Layer("HeatmapLayer", data=df[["lon", "lat", "taxi_rate"]], get_position=["lon", "lat"],
                               get_weight="taxi_rate", radius_pixels=70, opacity=0.4,
                               color_range=[[237, 248, 251], [191, 211, 230], [158, 188, 218],
                                            [140, 150, 198], [136, 86, 167], [129, 15, 124]]))
if show_zones and zones_path.is_file():
    zones = read(zones_path).query("slot == @slot").copy()
    zones["label"] = "ย่าน " + zones.zone_id
    zones["detail"] = [f"กล้องที่ขาดอยู่ติดกัน {r.n_cameras} ตัว · {r.names}" for r in zones.itertuples()]
    layers.insert(0, pdk.Layer("ScatterplotLayer", data=zones[["lon", "lat", "label", "detail"]],
                               get_position=["lon", "lat"], get_radius=1100, filled=True, stroked=True,
                               get_fill_color=[220, 38, 38, 25], get_line_color=[220, 38, 38, 200],
                               line_width_min_pixels=2, pickable=True))
    layers.append(pdk.Layer("TextLayer", data=zones[["lon", "lat", "zone_id"]], get_position=["lon", "lat"],
                            get_text="zone_id", get_size=16, get_color=[140, 20, 20],
                            get_alignment_baseline="'bottom'"))
if show_stands and poi_path.exists():
    stands = read(poi_path).query("category == 'taxi_stand'").copy()
    stands["label"] = stands.name.fillna("จุดจอดแท็กซี่")
    stands["detail"] = "จุดจอดแท็กซี่ · OpenStreetMap"
    layers.append(pdk.Layer("ScatterplotLayer", data=stands[["lat", "lon", "label", "detail"]],
                            get_position=["lon", "lat"], get_radius=40, radius_min_pixels=3,
                            get_fill_color=[45, 75, 155], pickable=True))

if show_traffy and complaints is not None:
    tr = complaints.copy()
    tr["label"] = "Traffy · " + tr["date"] + " · " + tr["cats"]
    tr["detail"] = tr["short"]
    layers.append(pdk.Layer("ScatterplotLayer", data=tr[["lat", "lon", "label", "detail"]],
                            get_position=["lon", "lat"], get_radius=70, radius_min_pixels=5,
                            get_fill_color=[124, 58, 237, 220], stroked=True, get_line_color=[255, 255, 255],
                            line_width_min_pixels=1, pickable=True))

st.pydeck_chart(pdk.Deck(layers=layers, map_provider="carto", map_style="light",
                         initial_view_state=pdk.ViewState(latitude=13.756, longitude=100.53, zoom=10.8),
                         tooltip={"text": "{label}\n{detail}"}))
counts = df.group.value_counts()
st.markdown("   ".join(f"{GROUPS[g][0]} **{counts.get(g, 0)}**" for g in GROUPS)
            + ("   🟦 จุดจอดแท็กซี่" if show_stands else "")
            + (f"   🟪 ร้องเรียนแท็กซี่ {len(complaints)} เรื่อง" if show_traffy and complaints is not None else ""))
if show_traffy:
    st.caption("จุดม่วง = เรื่องที่คนร้องเรียนผ่าน Traffy Fondue 25–31 ส.ค. ที่ติดหมวดแท็กซี่ (scrape ผ่าน API) · "
               "ส่วนใหญ่เป็นแท็กซี่จอดรอหรือจอดขวาง จึงบอกว่าแถวนั้นมีแท็กซี่วนอยู่ ใช้ตรวจไขว้กับที่กล้องนับได้")
st.caption("ชี้ที่จุดเพื่อดูรายละเอียด · วงแดงใหญ่ = ย่านที่มีกล้อง \"ขาด\" หลายตัวอยู่ใกล้กันในรัศมี 1.5 กม.")

# ---- top 10 as a bar chart ---------------------------------------------------------------
st.subheader("10 จุดที่แท็กซี่ขาดมากที่สุด")
top = df[df.group == "top"].sort_values("rank", ascending=False)
if len(top):
    names = [f"#{int(r)} {n[:38]}{'…' if len(n) > 38 else ''} ({c})" for r, n, c in zip(top["rank"], top.name, top.camera_id)]
    fig = go.Figure(go.Bar(
        x=top.gap, y=names, orientation="h",
        marker_color=["#DC2626" if a else "#F59E0B" for a in top.all_methods],
        text=[f"แท็กซี่ {t:.2f}/ภาพ" + ("  ✓ ทุกวิธีวัด" if a else "") for t, a in zip(top.taxi_rate, top.all_methods)],
        textposition="inside", insidetextanchor="start",
        hovertemplate="%{y}<br>คะแนนความขาด %{x:.2f}<extra></extra>"))
    fig.update_layout(height=420, margin=dict(l=10, r=10, t=10, b=40),
                      xaxis_title="คะแนนความขาด (ยิ่งยาว = คนน่าจะต้องการรถมากเมื่อเทียบกับแท็กซี่ที่ผ่าน)")
    st.plotly_chart(fig, width="stretch")
    st.caption("แท่งแดง = ติด 10 อันดับแรกทุกวิธีวัด (น่าเชื่อที่สุด) · แท่งส้ม = ติดในสูตรหลัก")
