from pathlib import Path

import plotly.graph_objects as go
import streamlit as st
from PIL import Image
from shared import GOLD, LIME, PINK, RAW, ROOT, SILVER, distances, gold, read, station_lines, taxi_complaints

st.title("Camera Drilldown")
cams = gold("camera_features").set_index("camera_id")
cid = st.selectbox("กล้อง", list(cams.index), format_func=lambda x: f"{x} · {cams.at[x, 'name']}")
cam = cams.loc[cid]
hours = gold("camera_hour")
day = hours[hours.hour.between(7, 17)]
mine = day[day.camera_id == cid]
taxi_rate = mine.taxis.sum() / max(1, mine.n_frames_color.sum())
per_cam = day.groupby("camera_id")[["taxis", "n_frames_color"]].sum()
city = (per_cam.taxis / per_cam.n_frames_color.where(per_cam.n_frames_color > 0)).median()

# ---- headline numbers for this camera -------------------------------------------------
m1, m2, m3, m4 = st.columns(4)
m1.metric("แท็กซี่ต่อภาพ (07–17 น.)", f"{taxi_rate:.2f}",
          f"{taxi_rate / city - 1:+.0%} เทียบกล้องทั่วไป" if city else None)
gaps = gold("gap_scores").query("camera_id == @cid").set_index("slot")
n_ranked = int(gold("gap_scores").query("slot == 'morning' and insufficient_data == False").shape[0])
for col, (slot, label) in zip((m2, m3), [("morning", "อันดับความขาด เช้า"), ("afternoon", "อันดับความขาด บ่าย")]):
    if slot in gaps.index and not bool(gaps.at[slot, "insufficient_data"]):
        col.metric(label, f"#{int(gaps.at[slot, 'rank'])}", help=f"จาก {n_ranked} กล้อง · #1 = แท็กซี่ขาดมากที่สุด")
    else:
        col.metric(label, "ข้อมูลไม่พอ")
complaints = taxi_complaints()
nearby = None
if complaints is not None:
    complaints = complaints.assign(dist_m=distances(complaints, cam.lat, cam.lon))
    nearby = complaints[complaints.dist_m <= 1000].sort_values("dist_m")
    m4.metric("ร้องเรียนเรื่องแท็กซี่ ใน 1 กม.", f"{len(nearby)} เรื่อง",
              help=f"จาก Traffy Fondue 25–31 ส.ค. · ทั้งกรุงเทพฯ มี {len(complaints)} เรื่องที่ติดหมวดแท็กซี่")
clusters_path = GOLD / "camera_clusters.csv"
if clusters_path.is_file():
    cl = read(clusters_path).set_index("camera_id")
    if cid in cl.index:
        st.caption(f"รูปแบบรถรายชั่วโมง (KMeans): **{cl.at[cid, 'cluster_name']}**")
if nearby is not None and len(nearby):
    with st.expander(f"เรื่องร้องเรียนเรื่องแท็กซี่ ใกล้กล้องนี้ ({len(nearby)} เรื่อง · Traffy Fondue)"):
        st.dataframe(nearby.assign(dist_m=nearby.dist_m.round(0).astype(int))[["date", "cats", "short", "dist_m"]]
                     .rename(columns={"date": "วันที่", "cats": "หมวด", "short": "รายละเอียด (ย่อ)", "dist_m": "ห่าง (ม.)"}),
                     hide_index=True, width="stretch")

# ---- this camera vs the typical camera, hour by hour ---------------------------------------
def hourly(frame, num, den, hours_range):
    g = frame[frame.hour.isin(hours_range)].groupby(["camera_id", "hour"])[[num, den]].sum()
    return (g[num] / g[den].where(g[den] > 0)).unstack("hour")


def compare_chart(num, den, hours_range, title, ytitle, colour):
    table = hourly(hours, num, den, hours_range)
    if cid not in table.index:
        st.caption("ไม่มีข้อมูล")
        return
    fig = go.Figure()
    fig.add_bar(x=[f"{h:02d}" for h in table.columns], y=table.loc[cid], name="กล้องนี้", marker_color=colour)
    fig.add_scatter(x=[f"{h:02d}" for h in table.columns], y=table.median(), name="กล้องทั่วไป (ค่ากลาง)",
                    mode="lines+markers", line=dict(color="#555555", dash="dash"))
    fig.update_layout(title=title, xaxis_title="ชั่วโมง (น.)", yaxis_title=ytitle, height=330,
                      legend=dict(orientation="h", y=-0.3), margin=dict(l=10, r=10, t=40, b=10))
    st.plotly_chart(fig, width="stretch")


left, right = st.columns(2)
with left:
    compare_chart("taxis", "n_frames_color", range(7, 18), "แท็กซี่ที่เห็นต่อภาพ", "คัน/ภาพ", PINK)
with right:
    compare_chart("vehicles", "n_frames", range(6, 21), "รถทุกชนิดที่เห็นต่อภาพ", "คัน/ภาพ", LIME)
st.caption("แท่ง = กล้องนี้ · เส้นประ = ค่ากลางของทุกกล้องในชั่วโมงเดียวกัน · แท่งต่ำกว่าเส้น = เห็นน้อยกว่ากล้องทั่วไป "
           "· แท็กซี่ดูได้เฉพาะ 07–17 น. เพราะกลางคืนแยกสีไม่ได้")

gh_path = GOLD / "gap_hourly.parquet"
if gh_path.is_file():
    gh = read(gh_path)
    gh = gh[gh.camera_id.astype(str) == str(cid)].sort_values("hour")
    if len(gh):
        bh = read(GOLD / "best_hours.csv")
        bh = bh[bh.camera_id.astype(str) == str(cid)]
        start = int(bh.start_hour.iloc[0]) if len(bh) else None
        st.subheader("ควรมารอช่วงไหน")
        in_window = gh.hour.isin([start, start + 1]) if start is not None else gh.hour < 0
        fig = go.Figure(go.Bar(
            x=[f"{h:02d}" for h in gh.hour], y=gh.gap,
            marker_color=["#DC2626" if w else ("#F59E0B" if v > 0 else "#22A05A") for w, v in zip(in_window, gh.gap)],
            customdata=gh[["taxi_rate", "persons_pf"]],
            hovertemplate="%{x}:00<br>คะแนนความขาด %{y:.2f}<br>แท็กซี่ %{customdata[0]:.2f}/ภาพ · คน %{customdata[1]:.2f}/ภาพ<extra></extra>"))
        fig.add_hline(y=0, line_color="#555555")
        fig.update_layout(height=300, xaxis_title="ชั่วโมง (น.)", yaxis_title="คะแนนความขาด",
                          margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, width="stretch")
        st.caption((f"ช่วงที่ควรมา: **{bh.window.iloc[0]} น.** (แท่งแดง) · " if start is not None else "")
                   + "ส้ม = แท็กซี่ค่อนข้างขาด · เขียว = แท็กซี่พอ · เทียบกับทุกจุดทุกชั่วโมง เผื่อเวลา ±1 ชม.")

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
