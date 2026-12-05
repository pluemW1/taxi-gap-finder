"""Taxi labeling app.  Run:  streamlit run src/label_app.py

Each member picks their set (1, 2 or 3), labels every crop, then commits
data/label/labels_set<N>.csv and pushes.
"""
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

LAB = Path(__file__).resolve().parents[1] / "data" / "label"
LABELS = {
    "taxi_yellow_green": "🟩🟨 แท็กซี่เขียวเหลือง / เหลือง",
    "taxi_pink": "🩷 แท็กซี่ชมพู",
    "taxi_other": "🟧 แท็กซี่สีอื่น (ส้ม ฟ้า แดง-น้ำเงิน ม่วง ...)",
    "not_taxi": "🚗 ไม่ใช่แท็กซี่",
    "unclear": "❓ ไม่ชัด / ไม่ใช่รถ / กรอบผิด",
}
COLS = ["crop_id", "label", "labeler", "labeled_at"]

st.set_page_config(page_title="Taxi labeling", layout="wide")
st.title("🚕 Taxi labeling")

man = pd.read_csv(LAB / "manifest.csv")
set_no = st.sidebar.selectbox("ชุดของฉัน", [1, 2, 3])
name = st.sidebar.text_input("ชื่อ", value="")
out = LAB / f"labels_set{set_no}.csv"
done = pd.read_csv(out) if out.exists() else pd.DataFrame(columns=COLS)

mine = man[man.assigned_set == set_no]
todo = mine[~mine.crop_id.isin(done.crop_id)]
st.progress(len(done) / max(1, len(mine)), text=f"{len(done)} / {len(mine)}")

with st.sidebar.expander("วิธีดูว่าเป็นแท็กซี่ไหม", expanded=True):
    st.markdown(
        "- มี **ป้ายไฟบนหลังคา** (TAXI-METER)\n"
        "- **สองสี**: ท่อนล่างเขียว ท่อนบนเหลือง หรือสีชมพูทั้งคัน\n"
        "- รถเก๋งสีแดง/ชมพูทั่วไปที่ไม่มีป้ายหลังคา → **ไม่ใช่แท็กซี่**\n"
        "- ดูภาพเต็มด้านขวาประกอบได้ (กรอบแดง)\n"
        "- ถ้ากรอบไม่ใช่รถ หรือมองไม่ออกจริง ๆ → **ไม่ชัด**"
    )

if st.sidebar.button("↩️ ย้อน 1 รูป") and len(done):
    done.iloc[:-1].to_csv(out, index=False)
    st.rerun()

if todo.empty:
    st.success(f"ครบแล้ว 🎉  ต่อไป: git add data/label/labels_set{set_no}.csv แล้ว commit + push")
    st.dataframe(done["label"].value_counts())
    st.stop()

row = todo.iloc[0]
c1, c2 = st.columns([1, 2])
c1.image(str(LAB / "crops" / f"{row.crop_id}.jpg"), width=260, caption="รถที่ต้องตัดสิน")
c2.image(str(LAB / "context" / f"{row.crop_id}.jpg"), width=520, caption=f"กล้อง {row.camera_id}")

for key, text in LABELS.items():
    if c1.button(text, key=key, use_container_width=True):
        rec = pd.DataFrame([[row.crop_id, key, name or f"set{set_no}", datetime.now().isoformat()]],
                           columns=COLS)
        rec.to_csv(out, mode="a", header=not out.exists(), index=False)
        st.rerun()
