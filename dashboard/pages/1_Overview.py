import streamlit as st
from shared import ROOT, gold, scatter, scores, slot_picker

st.title("Taxi Gap Finder")
st.write("กล้องไหนในกรุงเทพฯ เห็นแท็กซี่น้อย เมื่อเทียบกับคนเดินถนนและสถานที่รอบกล้อง")
hours = gold("camera_hour")
metrics = [
    ("ภาพที่ประมวลผล (ภาพ)", hours.n_frames.sum()), ("รถที่ตรวจพบ (คัน)", hours.cars.sum()),
    ("แท็กซี่ที่ตรวจพบ (คัน)", hours.taxis.sum()), ("กล้องที่มีภาพ (กล้อง)", hours.camera_id.nunique()),
]
for col, (label, value) in zip(st.columns(4), metrics):
    col.metric(label, f"{value:,}")
st.caption("ยอดรถและแท็กซี่รวมการตรวจพบในแต่ละภาพ รถคันเดิมอาจปรากฏหลายภาพ")
st.image(str(ROOT / "assets/architecture.png"), caption="เส้นทางข้อมูลจากกล้องและแหล่งเสริมถึงแดชบอร์ด")
st.subheader("What attracts taxis")
scatter(scores(slot_picker()).query("insufficient_data == False"), "n_station")
