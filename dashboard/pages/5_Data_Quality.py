import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from shared import GOLD, LIME, PINK, ROOT, gold, read

st.title("Data Quality")
st.write("ข้อมูลดิบไม่สมบูรณ์แค่ไหน ทำความสะอาดอะไรไปบ้าง และโมเดลแม่นแค่ไหน")


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


# ---- 1. headline numbers ---------------------------------------------------------------
q = load_json(GOLD / "quality_summary.json")
if q:
    cols = st.columns(5)
    for col, (label, value) in zip(cols, [
        ("ภาพทั้งหมด", q["images_total"]), ("ภาพขาว (กล้องเสีย)", q["blank"]),
        ("ช่วงเวลาที่ภาพหาย", q["missing_slots_total"]), ("ภาพที่ใช้ได้", q["usable"]),
        ("ภาพที่ดูสีแท็กซี่ได้", q["usable_color"]),
    ]):
        col.metric(label, f"{value:,}")
    st.caption("ภาพซ้ำ 0 · ภาพเปิดไม่ได้ "
               f"{q['corrupt']} · ภาพขาวเกิดเฉพาะช่วง "
               + ", ".join(f"{int(h):02d}:00 ({n})" for h, n in q["blank_by_hour"].items())
               + " → เป็นปัญหาของระบบ ไม่ใช่ของกล้องตัวใดตัวหนึ่ง")
else:
    st.info("ยังไม่มี data/gold/quality_summary.json · รัน python src/aggregate.py")

# ---- 2. missing frames heatmap -----------------------------------------------------------
qh_path = GOLD / "quality_hourly.parquet"
if qh_path.is_file():
    qh = read(qh_path)
    pct = (100 * qh.received.clip(upper=qh.expected) / qh.expected).round(0)
    m = qh.assign(pct=pct).pivot(index="date", columns="hour", values="pct")
    days = [pd.Timestamp(d).strftime("%a %d %b") for d in m.index]
    text = [[("" if v >= 98 else f"{v:.0f}%") for v in row] for row in m.values]
    fig = go.Figure(go.Heatmap(z=m.values, x=[f"{h:02d}" for h in m.columns], y=days, text=text,
                               texttemplate="%{text}", zmin=0, zmax=100, colorscale="RdYlGn",
                               colorbar_title="% ที่ได้", hovertemplate="%{y} %{x}:00<br>ได้ภาพ %{z:.0f}%<extra></extra>"))
    fig.update_layout(title="ได้ภาพครบกี่ % ในแต่ละชั่วโมง (เขียว = ครบ · แดง = หาย · ช่องที่มีตัวเลข = ขาดเกิน 2%)",
                      xaxis_title="ชั่วโมง (น.)", yaxis_title="", height=330)
    st.plotly_chart(fig, width="stretch")
    worst = qh.sort_values("missing", ascending=False).head(3)
    st.caption("หายมากสุด: " + " · ".join(f"{r.date} {r.hour:02d}:00 ({r.missing} ภาพ)" for r in worst.itertuples()))

# ---- 3. per-camera health -----------------------------------------------------------------
cq_path = GOLD / "camera_quality.parquet"
if cq_path.is_file():
    cq = read(cq_path).merge(gold("camera_features")[["camera_id", "name", "yolo_weak"]]
                             if "yolo_weak" in gold("camera_features") else gold("camera_features")[["camera_id", "name"]],
                             on="camera_id", how="left")
    cq["received_pct"] = (100 * cq.received / cq.expected).round(1)
    st.subheader("สุขภาพกล้องรายตัว")
    c1, c2 = st.columns(2)
    c1.metric("กล้องที่ได้ภาพ ≥ 95%", f"{(cq.received_pct >= 95).sum()} / {len(cq)}")
    if "yolo_weak" in cq:
        c2.metric("กล้องที่ YOLO นับรถไม่ค่อยได้", f"{int(cq.yolo_weak.sum())}",
                  help="ช่วงกลางวัน YOLO เจอรถน้อยกว่า 1 คันต่อภาพ (มักเป็นเพราะมุมกล้อง) → ไม่ใช้จัดอันดับ")
    show = ["camera_id", "name", "received", "expected", "received_pct", "missing", "blank", "dark",
            "usable_color"] + (["yolo_weak"] if "yolo_weak" in cq else [])
    st.dataframe(cq[show].sort_values("received_pct"), hide_index=True, width="stretch",
                 column_config={"received_pct": st.column_config.ProgressColumn(
                     "ได้ภาพ (%)", min_value=0, max_value=100, format="%.1f")})

# ---- 4. model quality ---------------------------------------------------------------------
st.subheader("ความแม่นของโมเดล")
c1, c2 = st.columns(2)
rep = load_json(GOLD / "taxi_model_report.json")
with c1:
    st.markdown("**ตัวแยกแท็กซี่** (5-fold CV บน label ที่ทำเอง)")
    if rep:
        key = next((k for k in rep if k.startswith("counted_taxis")), "binary_taxi")
        m = rep[key]
        a, b, c = st.columns(3)
        a.metric("Precision", f"{m['precision']:.2f}"); b.metric("Recall", f"{m['recall']:.2f}")
        c.metric("F1", f"{m['f1']:.2f}")
        names = {"taxi_yellow_green": "แท็กซี่เขียวเหลือง", "taxi_pink": "แท็กซี่ชมพู",
                 "taxi_other": "แท็กซี่สีอื่น (ไม่นับ)", "not_taxi": "รถทั่วไป (ไม่ใช่แท็กซี่)"}
        per = pd.DataFrame(rep["per_class"]).T.reindex([k for k in reversed(names) if k in rep["per_class"]])
        bar = go.Figure(go.Bar(x=per["recall"] * 100, y=[f"{names[k]} · {int(n)} คัน" for k, n in zip(per.index, per["support"])],
                               orientation="h",
                               marker_color=[LIME if r >= .8 else ("#F59E0B" if r >= .6 else PINK) for r in per["recall"]],
                               text=[f"{r:.0%}" for r in per["recall"]],
                               textposition="outside"))
        bar.update_layout(title="ทายชนิดรถถูกกี่ %", xaxis=dict(range=[0, 112], ticksuffix="%", title=""),
                          height=250, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(bar, width="stretch")
        st.caption(f"label ที่ใช้ {rep['n_labels_used']} รูป · ตัวกรองสีทำแท็กซี่หลุด "
                   f"{rep['prefilter']['taxis_lost_by_colour_filter']} จาก {rep['prefilter']['labelled_taxis']} คัน")
    else:
        st.info("ยังไม่มี taxi_model_report.json")
with c2:
    st.markdown("**YOLO เทียบกับการนับมือ**")
    yv = load_json(ROOT / "reports" / "yolo_validation.json")
    if yv:
        order = [("day", "กลางวัน"), ("dense", "รถแน่น"), ("rain", "ฝนตก"), ("night", "กลางคืน")]
        rec = [(yv[k]["four_plus"]["recall"] or 0) * 100 for k, _ in order if k in yv]
        fig = go.Figure(go.Bar(x=[t for k, t in order if k in yv], y=rec, marker_color=LIME,
                               text=[f"{r:.0f}%" for r in rec], textposition="outside"))
        fig.update_layout(title="YOLO หารถ 4 ล้อเจอกี่ % ของที่นับด้วยมือ", yaxis=dict(range=[0, 110], ticksuffix="%"),
                          height=260, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig, width="stretch")
        allv = yv.get("all", {})
        a1, a2, a3 = st.columns(3)
        a1.metric("กรอบรถถูก", f"{allv['four_plus']['precision']:.0%}")
        a2.metric("เจอมอไซค์", f"{allv['two_wheel']['recall']:.0%}")
        a3.metric("คนเดินจริง", f"{allv['persons']['precision']:.0%}",
                  help="กรอบ 'คน' ที่เป็นคนเดินเท้าจริง ที่เหลือส่วนใหญ่เป็นคนขี่มอไซค์")
        st.caption(f"จากการนับมือ {allv.get('frames', 0)} ภาพ (ไม่นับภาพที่มืด/เบลอจนไม่มั่นใจ)")
    else:
        st.info("ยังไม่ได้นับมือ · python src/make_validation.py แล้ว streamlit run src/validate_app.py")

# ---- 5. examples ---------------------------------------------------------------------------
ex = ROOT / "reports" / "figures" / "data_quality_examples.jpg"
if ex.is_file():
    st.subheader("ตัวอย่างข้อมูลเสีย")
    st.image(str(ex), width="stretch",
             caption="ภาพขาว · นาฬิกาบนภาพผิด (ใช้เวลาจากชื่อไฟล์แทน) · กลางคืนดูสีไม่ได้")
