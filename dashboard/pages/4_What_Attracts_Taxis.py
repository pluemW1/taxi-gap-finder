import plotly.graph_objects as go
import streamlit as st
from shared import FEATURES, GOLD, LIME, read, scatter, scores, slot_picker

st.title("What attracts taxis")
slot = slot_picker()
feature = st.selectbox("ลักษณะพื้นที่", list(FEATURES), format_func=FEATURES.get)
scatter(scores(slot).query("insufficient_data == False"), feature)
st.caption("หนึ่งจุดคือหนึ่งกล้องที่มีข้อมูลเพียงพอในช่วงเวลาที่เลือก ความสัมพันธ์ในกราฟไม่ได้ยืนยันสาเหตุ")
path = GOLD / "feature_importance.csv"
if path.is_file():
    values = read(path).sort_values("importance")
    chart = go.Figure(go.Bar(x=values.importance, y=values.feature, orientation="h", marker_color=LIME))
    chart.update_layout(title="ความสำคัญของตัวแปรในโมเดล", xaxis_title="ความสำคัญ (คะแนนจากโมเดล)",
                        yaxis_title="ตัวแปร")
    st.plotly_chart(chart, width="stretch")
