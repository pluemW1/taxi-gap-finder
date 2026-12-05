from pathlib import Path

import plotly.graph_objects as go
import streamlit as st
from shared import LIME, PINK, RAW, ROOT, SILVER, distances, gold, read, station_lines

st.title("Camera Drilldown")
cams = gold("camera_features").set_index("camera_id")
cid = st.selectbox("กล้อง", list(cams.index), format_func=lambda x: f"{x} · {cams.at[x, 'name']}")
cam = cams.loc[cid]
hour = gold("camera_hour").query("camera_id == @cid")
by_hour = hour.groupby("hour")[["taxis", "persons", "n_frames"]].sum()
by_hour = by_hour.loc[by_hour.n_frames > 0]
fig = go.Figure()
for key, label, color in [("taxis", "แท็กซี่ (คัน/ภาพ)", PINK), ("persons", "คน (คน/ภาพ)", LIME)]:
    fig.add_scatter(x=by_hour.index, y=by_hour[key]/by_hour.n_frames, name=label,
                    mode="lines+markers", line_color=color)
fig.update_layout(title="แท็กซี่และคนเฉลี่ยต่อภาพ แยกตามชั่วโมง", xaxis_title="เวลาในกรุงเทพฯ (น.)",
                  yaxis_title="จำนวนต่อภาพ (คัน หรือ คน)", xaxis_dtick=1)
st.plotly_chart(fig, width="stretch")

st.subheader("ภาพตัวอย่างจากกล้อง")
images = sorted((RAW / "images" / cid).glob(f"{cid}_????????_??????.jpg"))
if images:
    indices = sorted({0, len(images)//2, len(images)-1})
    for col, i in zip(st.columns(len(indices)), indices):
        col.image(str(images[i]), caption=images[i].stem)
else:
    st.caption("ยังไม่มีภาพของกล้องนี้ใน data/raw/images")

st.subheader("ภาพแท็กซี่ที่ตรวจพบ")
crop_file = SILVER / "taxi_crops.parquet"
visible = []
if crop_file.exists():
    crops = read(crop_file)
    key = next((k for k in ("crop_path", "path", "image_path", "file_path") if k in crops), None)
    if "camera_id" in crops and key:
        for value in crops.loc[crops.camera_id == cid, key].dropna():
            path = Path(value)
            match = next((base/path for base in (ROOT, SILVER, ROOT/"data") if (base/path).is_file()), None)
            if match:
                visible.append(match)
            if len(visible) == 3:
                break
if visible:
    for col, path in zip(st.columns(len(visible)), visible):
        col.image(str(path), caption=path.name)
else:
    st.caption("ยังไม่มีภาพตัดที่เปิดได้สำหรับกล้องนี้")

st.subheader("สถานที่ในรัศมี 500 เมตร")
poi_file = RAW / "osm_poi.csv"
if poi_file.exists():
    places = read(poi_file).copy()
    places["distance_m"] = distances(places, cam.lat, cam.lon)
    nearby = places.loc[places.distance_m <= 500].sort_values("distance_m")
    fields = ["category", "name", "distance_m"]
    wiki_file = RAW / "wiki_stations.csv"
    if wiki_file.exists():
        stations = nearby.category == "station"
        matches = station_lines(nearby.loc[stations, "name"], read(wiki_file))
        nearby.loc[stations, "สายรถไฟ (Wikipedia)"] = nearby.loc[stations, "name"].map(matches)
        fields.append("สายรถไฟ (Wikipedia)")
    st.dataframe(nearby[fields], hide_index=True,
                 column_config={"distance_m": st.column_config.NumberColumn("ระยะ (ม.)", format="%.0f")})
    st.caption("แหล่งพิกัดสถานที่ © OpenStreetMap contributors")
else:
    st.info("รัน python scrape/osm.py เพื่อดูรายชื่อสถานที่")
