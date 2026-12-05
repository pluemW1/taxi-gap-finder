from pathlib import Path

import plotly.graph_objects as go
import streamlit as st
from PIL import Image
from shared import GOLD, LIME, PINK, RAW, ROOT, SILVER, distances, gold, read, station_lines

st.title("Camera Drilldown")
cams = gold("camera_features").set_index("camera_id")
cid = st.selectbox("กล้อง", list(cams.index), format_func=lambda x: f"{x} · {cams.at[x, 'name']}")
cam = cams.loc[cid]
clusters_path = GOLD / "camera_clusters.csv"
if clusters_path.is_file():
    cl = read(clusters_path).set_index("camera_id")
    if cid in cl.index:
        st.caption(f"รูปแบบรถรายชั่วโมง (KMeans): **{cl.at[cid, 'cluster_name']}**")
hour = gold("camera_hour").query("camera_id == @cid")
cols = ["taxis", "persons", "n_frames"] + (["n_frames_color"] if "n_frames_color" in hour else [])
by_hour = hour.groupby("hour")[cols].sum()
by_hour = by_hour.loc[by_hour.n_frames > 0]
# taxis are only judged on frames bright enough to see colour (07-17 h)
taxi_den = by_hour["n_frames_color"].where(by_hour["n_frames_color"] > 0) if "n_frames_color" in by_hour else by_hour.n_frames
fig = go.Figure()
fig.add_scatter(x=by_hour.index, y=by_hour.taxis / taxi_den, name="แท็กซี่ (คัน/ภาพ)",
                mode="lines+markers", line_color=PINK)
fig.add_scatter(x=by_hour.index, y=by_hour.persons / by_hour.n_frames, name="คน (คน/ภาพ)",
                mode="lines+markers", line_color=LIME)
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
shown = []
if crop_file.exists():
    crops = read(crop_file)
    taxis = crops.loc[(crops.camera_id == cid) & crops.is_taxi]
    for r in taxis.sample(min(len(taxis), 30), random_state=0).itertuples():
        frame = RAW / "images" / cid / f"{r.image_id}.jpg"       # taxi_crops stores boxes, not files
        if frame.is_file():
            w, h = r.x2 - r.x1, r.y2 - r.y1
            box = (max(0, r.x1 - .15 * w), max(0, r.y1 - .15 * h), r.x2 + .15 * w, r.y2 + .15 * h)
            shown.append((Image.open(frame).convert("RGB").crop(tuple(int(v) for v in box)),
                          f"{str(r.taxi_class).replace('taxi_', '')} · {r.image_id[-15:-7]} {r.image_id[-6:-4]}:{r.image_id[-4:-2]}"))
        if len(shown) == 6:
            break
    st.caption(f"กล้องนี้ตรวจพบแท็กซี่ {len(taxis):,} ครั้ง (07–17 น.) · สุ่มมาแสดง {len(shown)} ภาพ")
if shown:
    for col, (img, cap) in zip(st.columns(len(shown)), shown):
        col.image(img, caption=cap, width="stretch")
else:
    st.caption("ภาพตัดแท็กซี่ต้องใช้ data/silver/taxi_crops.parquet และ data/raw/images (มีเฉพาะเครื่องที่รัน pipeline)")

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
