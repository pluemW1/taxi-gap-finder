"""Manual counting app for the YOLO validation pack.  Run:  streamlit run src/validate_app.py

Two people can count at the same time: each picks a set in the sidebar and writes
data/validation/counts_set<N>.csv (commit + push only your own file)."""
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

VAL = Path(__file__).resolve().parents[1] / "data" / "validation"
COLS = ["sample_id", "manual_four_plus", "manual_two_wheel", "manual_persons",
        "false_ids", "unsure", "note", "counted_at"]

st.set_page_config(page_title="YOLO validation", layout="wide")
man_all = pd.read_csv(VAL / "manifest.csv")
set_no = st.sidebar.selectbox("ชุดของฉัน", sorted(man_all.assigned_set.unique()))
man = man_all[man_all.assigned_set == set_no].reset_index(drop=True)
OUT = VAL / f"counts_set{set_no}.csv"
done = pd.read_csv(OUT, dtype={"false_ids": str, "note": str}) if OUT.exists() else pd.DataFrame(columns=COLS)
done = done.fillna({"false_ids": "", "note": ""})

with st.sidebar:
    st.progress(len(done) / len(man), text=f"{len(done)} / {len(man)} ภาพ")
    todo = [s for s in man.sample_id if s not in set(done.sample_id)]
    default = todo[0] if todo else man.sample_id.iloc[0]
    sid = st.selectbox("ภาพ", man.sample_id, index=int(man.index[man.sample_id == default][0]))
    if not todo:
        st.success(f"ครบชุด {set_no} แล้ว 🎉 commit + push ไฟล์ data/validation/counts_set{set_no}.csv")
    st.markdown(
        "**วิธีนับ (ดูภาพซ้าย)**\n"
        "- นับทุกคันที่มองออกว่าเป็นรถแยกคัน รวมรถจอด ถ้าบังกันจนมองไม่เห็นก็ไม่ต้องเดา\n"
        "- **4 ล้อขึ้นไป**: เก๋ง กระบะ แท็กซี่ ตู้ รถเมล์ รถบรรทุก ตุ๊กตุ๊ก\n"
        "- **2 ล้อ**: มอเตอร์ไซค์ จักรยาน (นับเป็นคัน ไม่นับคนขี่)\n"
        "- **คน**: นับเฉพาะคนเดินหรือยืน ไม่นับคนที่ขี่หรือนั่งบนรถ\n\n"
        "**กรอบผิด (ดูภาพขวา)**: ใส่เลขกรอบที่ไม่ใช่รถหรือคน กรอบซ้ำคันเดิม "
        "หรือกรอบชมพูที่เป็นคนขี่มอไซค์ คั่นด้วย , เช่น `3,7`\n\n"
        "สีกรอบ: เขียว = 4 ล้อ · ฟ้า = 2 ล้อ · ชมพู = คน\n\n"
        "ภาพมืดหรือเบลอจนนับไม่มั่นใจ ให้ติ๊ก **ไม่มั่นใจ**"
    )

row = man[man.sample_id == sid].iloc[0]
prev = done[done.sample_id == sid]
p = prev.iloc[0] if len(prev) else None
st.subheader(f"{sid} · {row.stratum} · กล้อง {row.camera_id} · {row.date} {int(row.hour):02d}:00")
st.image(str(VAL / "images" / f"{sid}.jpg"), width="stretch")

with st.form(f"f_{sid}"):
    c1, c2, c3 = st.columns(3)
    four = c1.number_input("🚗 4 ล้อขึ้นไป", 0, 200, int(p.manual_four_plus) if p is not None else 0)
    two = c2.number_input("🏍️ 2 ล้อ", 0, 200, int(p.manual_two_wheel) if p is not None else 0)
    ppl = c3.number_input("🚶 คนเดินเท้า", 0, 200, int(p.manual_persons) if p is not None else 0)
    false_ids = st.text_input("เลขกรอบผิด (คั่นด้วย ,)", p.false_ids if p is not None else "")
    c4, c5 = st.columns([1, 3])
    unsure = c4.checkbox("ไม่มั่นใจ", bool(p.unsure) if p is not None else False)
    note = c5.text_input("หมายเหตุ", p.note if p is not None else "")
    if st.form_submit_button("💾 บันทึก แล้วไปภาพถัดไป", use_container_width=True):
        rec = pd.DataFrame([[sid, four, two, ppl, false_ids.replace(" ", ""), int(unsure), note,
                             datetime.now().isoformat()]], columns=COLS)
        pd.concat([done[done.sample_id != sid], rec]).to_csv(OUT, index=False)
        st.rerun()
