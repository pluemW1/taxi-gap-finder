import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from shared import FEATURES, GOLD, LIME, PINK, read, scores, slot_picker

st.title("What attracts taxis")
st.write("จุดที่มีสถานที่แบบนี้อยู่ใกล้ ๆ เห็นแท็กซี่มากหรือน้อยกว่าจุดอื่นแค่ไหน")
slot = slot_picker()
df = scores(slot).query("insufficient_data == False").copy()

# yes/no version of every feature: "has at least one within 500 m" (station distance: within 1 km)
YES_NO = {k: (df[k] >= 1, f"มี{v}ในรัศมี 500 ม.") for k, v in FEATURES.items() if k != "dist_station_m"}
YES_NO["dist_station_m"] = (df["dist_station_m"] <= 1000, "อยู่ห่างสถานีรถไฟไม่เกิน 1 กม.")

rows = []
for key, (has, label) in YES_NO.items():
    with_, without = df.taxi_rate[has], df.taxi_rate[~has]
    if len(with_) and len(without):
        rows.append({"feature": key, "label": label, "n_with": len(with_), "n_without": len(without),
                     "diff": with_.median() / without.median() - 1})
cmp = pd.DataFrame(rows).sort_values("diff")

# ---- chart 1: every feature at once --------------------------------------------------------
few = (cmp.n_with < 5) | (cmp.n_without < 5)
fig = go.Figure(go.Bar(
    x=cmp["diff"] * 100, y=cmp.label, orientation="h",
    marker_color=[("#cfcfcf" if f else (LIME if d > 0 else PINK)) for d, f in zip(cmp["diff"], few)],
    text=[f"{d:+.0%}" for d in cmp["diff"]], textposition="outside",
    customdata=cmp[["n_with", "n_without"]],
    hovertemplate="%{y}<br>แท็กซี่ต่างจากจุดที่ไม่มี %{x:+.0f}%<br>มี %{customdata[0]} จุด · ไม่มี %{customdata[1]} จุด<extra></extra>"))
lim = max(25, float(np.abs(cmp["diff"]).max() * 100) * 1.25)
fig.add_vline(x=0, line_color="#555555")
cmp["label"] = [f"{l} ({a} จุด)" for l, a in zip(cmp.label, cmp.n_with)]
fig.update_traces(y=cmp.label)
fig.update_layout(title="จุดที่มีสถานที่นี้ เห็นแท็กซี่ต่างจากจุดที่ไม่มีกี่ %",
                  xaxis=dict(title="% แท็กซี่ต่อภาพ (ค่ากลาง) เทียบกับจุดที่ไม่มี", range=[-lim, lim], ticksuffix="%"),
                  height=380, margin=dict(l=10, r=10, t=50, b=10))
st.plotly_chart(fig, width="stretch")
st.caption("เขียว = แท็กซี่มากกว่า · ชมพู = น้อยกว่า · เทา = กลุ่มใดกลุ่มหนึ่งมีไม่ถึง 5 จุด เชื่อไม่ได้ · "
           "เป็นแค่ความสัมพันธ์ ไม่ได้แปลว่าสถานที่นั้นเป็นสาเหตุ")

# ---- chart 2: one feature in detail --------------------------------------------------------
st.subheader("ดูทีละลักษณะพื้นที่")
feature = st.selectbox("ลักษณะพื้นที่", list(FEATURES), format_func=FEATURES.get)
if feature == "dist_station_m":
    groups = pd.cut(df[feature], [-1, 500, 1000, 2000, np.inf],
                    labels=["≤ 500 ม.", "0.5–1 กม.", "1–2 กม.", "> 2 กม."])
    xtitle = "ระยะถึงสถานีรถไฟที่ใกล้ที่สุด"
else:
    groups = pd.cut(df[feature], [-1, 0, 1, 3, np.inf], labels=["ไม่มี", "1 แห่ง", "2–3 แห่ง", "4 แห่งขึ้นไป"])
    xtitle = f"จำนวน{FEATURES[feature]}ในรัศมี 500 ม."
g = df.groupby(groups, observed=True).taxi_rate.agg(["median", "size"])
fig2 = go.Figure(go.Bar(x=g.index.astype(str), y=g["median"], marker_color=PINK,
                        text=[f"{m:.2f}<br>({n} จุด)" for m, n in zip(g["median"], g["size"])],
                        textposition="outside"))
fig2.update_layout(title=f"แท็กซี่ต่อภาพ (ค่ากลาง) แยกตาม{FEATURES[feature]}", xaxis_title=xtitle,
                   yaxis_title="คัน/ภาพ", height=360, yaxis_range=[0, float(g["median"].max()) * 1.35],
                   margin=dict(l=10, r=10, t=50, b=10))
st.plotly_chart(fig2, width="stretch")
st.caption("ตัวเลขใต้แท่ง = จำนวนกล้องในกลุ่ม · กลุ่มที่มีไม่กี่จุด ค่าจะเหวี่ยงง่าย")

path = GOLD / "feature_importance.csv"
if path.is_file():
    with st.expander("รายละเอียดโมเดล (Random Forest)"):
        values = read(path).sort_values("importance")
        names = values.feature.map(lambda f: FEATURES.get(f, {"persons_per_frame": "คนต่อภาพ"}.get(f, f)))
        chart = go.Figure(go.Bar(x=values.importance, y=names, orientation="h", marker_color=LIME))
        chart.update_layout(title="ตัวแปรไหนช่วยทำนายจำนวนแท็กซี่ได้", height=360,
                            xaxis_title="ความสำคัญ (ใกล้ 0 = แทบไม่ช่วย)", margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(chart, width="stretch")
        st.caption("โมเดลทำนายข้ามกล้องได้แย่ (R² ต่ำกว่า 0) → สถานที่รอบกล้องอธิบายจำนวนแท็กซี่ได้น้อย")
