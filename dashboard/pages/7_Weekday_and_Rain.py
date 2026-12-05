import plotly.graph_objects as go
import streamlit as st
from shared import GOLD, LIME, PINK, read

st.title("Weekday, weekend & rain")
st.write("วันหยุดและวันฝนตก แท็กซี่กับคนเปลี่ยนไปแค่ไหน และจุดที่ขาดเปลี่ยนไหม")

if not all((GOLD / n).is_file() for n in ["time_effects.csv", "daily_summary.csv", "gap_daytype.csv"]):
    st.info("ยังไม่มีผล · รัน notebooks/time_patterns.ipynb (หรือ python pipeline.py)")
    st.stop()

# ---- 1. effect sizes ---------------------------------------------------------------------
eff = read(GOLD / "time_effects.csv")
eff = eff[eff.target.isin(["taxis", "persons", "vehicles"])]
NAMES = {"taxis": "แท็กซี่", "persons": "คนเดินถนน", "vehicles": "รถทั้งหมด"}
COLOURS = {"taxis": PINK, "persons": LIME, "vehicles": "#9CA3AF"}
TITLES = {"weekend": "เสาร์–อาทิตย์ เทียบวันธรรมดา", "rainy": "วันฝนตก (> 10 มม.) เทียบวันฝนน้อย"}
cols = st.columns(eff.effect.nunique())
for col, (term, sub) in zip(cols, eff.groupby("effect", sort=False)):
    sub = sub.set_index("target").reindex([t for t in NAMES if t in set(sub.target)])
    pct = 100 * (sub.rate_ratio - 1)
    fig = go.Figure(go.Bar(
        x=[f"{NAMES[t]}<br><b>{v:+.0f}%</b>" for t, v in zip(sub.index, pct)], y=pct,
        marker_color=[COLOURS[t] for t in sub.index],
        error_y=dict(type="data", symmetric=False, array=100 * (sub.ci_high - sub.rate_ratio),
                     arrayminus=100 * (sub.rate_ratio - sub.ci_low), color="#555555")))
    fig.add_hline(y=0, line_color="#555555")
    fig.update_layout(title=TITLES.get(term, term), height=360, yaxis=dict(title="% เปลี่ยน", ticksuffix="%",
                      range=[min(-40, pct.min() - 15), max(20, pct.max() + 15)]), margin=dict(l=10, r=10, t=50, b=10))
    col.plotly_chart(fig, width="stretch")
def verdict(term, target):
    r = eff[(eff.effect == term) & (eff.target == target)]
    if r.empty:
        return None
    r = r.iloc[0]
    sure = r.ci_low > 1 or r.ci_high < 1
    return f"{NAMES[target]} {100 * (r.rate_ratio - 1):+.0f}%" + ("" if sure else " (ยังไม่ชัด)")


notes = [f"{TITLES[t].split(' ')[0]}: " + ", ".join(v for v in (verdict(t, x) for x in NAMES) if v)
         for t in TITLES if t in set(eff.effect)]
st.caption("คุมกล้องและชั่วโมงแล้ว (Poisson regression) · เส้นดำ = ช่วงความเชื่อมั่น 95% ถ้าคร่อม 0% แปลว่ายังสรุปไม่ได้ · "
           + " · ".join(notes) + " · มีข้อมูลแค่ 7 วัน")

# ---- 2. each day ------------------------------------------------------------------------
st.subheader("ทีละวัน เทียบกับวันปกติ")
daily = read(GOLD / "daily_summary.csv").sort_values("date")
THAI_DAY = {"Mon": "จ.", "Tue": "อ.", "Wed": "พ.", "Thu": "พฤ.", "Fri": "ศ.", "Sat": "ส.", "Sun": "อา."}
labels = [f"{THAI_DAY.get(n, n)} {d[-2:]}<br>🌧 {r:.1f} มม." if r == r else f"{THAI_DAY.get(n, n)} {d[-2:]}"
          for n, d, r in zip(daily.weekday_name, daily.date.astype(str), daily.rain_mm)]
fig = go.Figure()
fig.add_bar(x=labels, y=daily.taxi_index, name="แท็กซี่", marker_color=PINK,
            text=[f"{v:.0f}" for v in daily.taxi_index], textposition="outside")
fig.add_bar(x=labels, y=daily.persons_index, name="คน", marker_color=LIME,
            text=[f"{v:.0f}" for v in daily.persons_index], textposition="outside")
fig.add_hline(y=100, line_dash="dash", line_color="#888888")
fig.update_layout(barmode="group", height=380, yaxis=dict(title="ดัชนี (100 = วันปกติ)", range=[0, 135]),
                  legend=dict(orientation="h", y=1.1), margin=dict(l=10, r=10, t=30, b=10))
st.plotly_chart(fig, width="stretch")
st.caption("ปรับตามชั่วโมงแล้ว (เช่น 27 ส.ค. ภาพเช้าหาย ก็ไม่ทำให้ค่าเพี้ยน) · ส.–อา. แท่งเขียวลดชัด · "
           "วันฝนตกในวันธรรมดา (ศ. 28, จ. 31) แท็กซี่สูงกว่าวันแห้ง (อ. 25, พ. 26) เล็กน้อย")

# ---- 3. which places change on weekends ---------------------------------------------------
st.subheader("จุดที่ขาด วันธรรมดา vs เสาร์–อาทิตย์")
gd = read(GOLD / "gap_daytype.csv")
wide = gd.pivot(index="camera_id", columns="day_type", values="rank")
if {"weekday", "weekend"} <= set(wide.columns):
    names = gd.drop_duplicates("camera_id").set_index("camera_id").name.astype(str)
    focus = wide[(wide.weekday <= 10) | (wide.weekend <= 10)].sort_values("weekday", ascending=False)
    lab = [f"{names[c][:34]}{'…' if len(names[c]) > 34 else ''} ({c})" for c in focus.index]
    fig = go.Figure()
    for (_, r), y in zip(focus.iterrows(), lab):
        colour = "#DC2626" if r.weekend < r.weekday else ("#2563EB" if r.weekend > r.weekday else "#9CA3AF")
        fig.add_scatter(x=[r.weekday, r.weekend], y=[y, y], mode="lines", line=dict(color=colour, width=3),
                        showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=focus.weekday, y=lab, mode="markers", name="วันธรรมดา",
                    marker=dict(size=12, color="#374151"), hovertemplate="วันธรรมดา อันดับ %{x}<extra></extra>")
    fig.add_scatter(x=focus.weekend, y=lab, mode="markers", name="เสาร์–อาทิตย์",
                    marker=dict(size=12, color="#F59E0B", symbol="diamond"),
                    hovertemplate="เสาร์–อาทิตย์ อันดับ %{x}<extra></extra>")
    fig.update_layout(height=470, xaxis=dict(title="อันดับความขาด (1 = ขาดที่สุด)", autorange="reversed"),
                      legend=dict(orientation="h", y=1.08), margin=dict(l=10, r=10, t=30, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("เส้นแดง = วันหยุดขาดมากขึ้น (อันดับขยับขึ้น) · เส้นน้ำเงิน = วันหยุดขาดน้อยลง · "
               "จุดส่วนใหญ่ติดอันดับทั้งสองแบบ ทีมยังใช้รายชื่อเดิมได้ แต่จุดใกล้โรงเรียนสำคัญแค่วันธรรมดา")
