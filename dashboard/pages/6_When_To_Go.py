import plotly.graph_objects as go
import streamlit as st
from shared import GOLD, LIME, PINK, read

st.title("When to go")
st.write("ช่วงไหนของวันที่คนเยอะแต่แท็กซี่น้อย และแต่ละจุดควรไปรอกี่โมง")

needed = ["city_hourly.csv", "best_hours.csv", "gap_hourly.parquet"]
if not all((GOLD / n).is_file() for n in needed):
    st.info("ยังไม่มีผลรายชั่วโมง · รัน notebooks/time_patterns.ipynb (หรือ python pipeline.py)")
    st.stop()

# ---- 1. city-wide: people vs taxis by hour ------------------------------------------------
st.subheader("ทั้งเมือง: คนกับแท็กซี่ในแต่ละชั่วโมง")
city = read(GOLD / "city_hourly.csv")
kind = st.radio("วัน", ["weekday", "weekend"], horizontal=True,
                format_func={"weekday": "วันธรรมดา", "weekend": "เสาร์–อาทิตย์"}.get)
c = city[city.day_type == kind].sort_values("hour")
hours = [f"{h:02d}" for h in c.hour]
fig = go.Figure()
for col, colour, name in [("persons_index", LIME, "คน"), ("taxi_index", PINK, "แท็กซี่")]:
    fig.add_scatter(x=hours + hours[::-1], y=list(c[f"{col}_hi"]) + list(c[f"{col}_lo"])[::-1], fill="toself",
                    fillcolor=colour, opacity=0.18, line=dict(width=0), hoverinfo="skip", showlegend=False)
    fig.add_scatter(x=hours, y=c[col], mode="lines+markers", name=name, line=dict(color=colour, width=3),
                    hovertemplate=name + " %{y:.0f}<extra></extra>")
short = c[c.persons_index_lo > c.taxi_index_hi]
for h in short.hour:
    fig.add_vrect(x0=f"{h:02d}", x1=f"{h:02d}", line_width=18, line_color="rgba(220,38,38,0.12)")
fig.add_hline(y=100, line_dash="dash", line_color="#888888")
fig.update_layout(height=380, xaxis_title="ชั่วโมง (น.)", yaxis_title="ดัชนี (100 = ค่าเฉลี่ยทั้งวัน)",
                  legend=dict(orientation="h", y=1.12), margin=dict(l=10, r=10, t=30, b=10), hovermode="x unified")
st.plotly_chart(fig, width="stretch")
st.caption("เส้นเขียวสูงกว่าชมพู = ชั่วโมงนั้นคนเยอะเมื่อเทียบกับแท็กซี่ · แถบแดง = ต่างกันชัด (ช่วงความเชื่อมั่น 95% ไม่ทับกัน)"
           + (f" · ช่วงที่ขาดชัด: {', '.join(f'{h:02d}' for h in short.hour)} น." if len(short) else ""))

# ---- 2. best place + time ---------------------------------------------------------------
st.subheader("10 จุดที่ควรไป และควรไปกี่โมง")
best = read(GOLD / "best_hours.csv").sort_values("rank").head(10).iloc[::-1]
labels = [f"{n[:34]}{'…' if len(n) > 34 else ''} ({cid})" for n, cid in zip(best.name.astype(str), best.camera_id)]
evening = best.start_hour >= 15
fig2 = go.Figure(go.Bar(
    x=best.window_gap, y=labels, orientation="h",
    marker_color=["#7C3AED" if e else "#DC2626" for e in evening],
    text=[f"{w} น.  ·  แท็กซี่ {t:.2f}/ภาพ (ทั้งเมือง {c:.2f})" for w, t, c in
          zip(best.window, best.window_taxi_rate, best.city_taxi_rate)],
    textposition="inside", insidetextanchor="start",
    hovertemplate="%{y}<br>คะแนนความขาด %{x:.2f}<extra></extra>"))
fig2.update_layout(height=430, xaxis_title="คะแนนความขาดใน 2 ชั่วโมงที่ดีที่สุด", margin=dict(l=10, r=10, t=10, b=40))
st.plotly_chart(fig2, width="stretch")
st.caption("แดง = ช่วงเช้า · ม่วง = ช่วงบ่าย/เย็น · ตัวเลขแท็กซี่เทียบกับค่ากลางของทั้งเมืองในชั่วโมงเดียวกัน")

# ---- 3. how many cameras peak when -------------------------------------------------------
all_best = read(GOLD / "best_hours.csv")
counts = all_best.window.value_counts().sort_index()
fig3 = go.Figure(go.Bar(x=[f"{w} น." for w in counts.index], y=counts.values,
                        marker_color=["#7C3AED" if int(w[:2]) >= 15 else "#DC2626" for w in counts.index],
                        text=counts.values, textposition="outside"))
fig3.update_layout(title="แต่ละช่วงเวลา มีกี่จุดที่ขาดที่สุดในช่วงนั้น", height=320, yaxis_title="จำนวนกล้อง",
                   yaxis_range=[0, counts.max() * 1.2], margin=dict(l=10, r=10, t=50, b=10))
st.plotly_chart(fig3, width="stretch")
st.caption("ส่วนใหญ่ขาดช่วงเช้า 07–09 น. เพราะคนออกจากบ้านพร้อมกันแต่แท็กซี่ยังออกมาน้อย · "
           "ตรวจด้วยการแบ่งวันเป็น 2 ชุด: ชั่วโมงที่ดีที่สุดตรงกันภายใน ±1 ชม. ประมาณ 2 ใน 3 ของกล้อง จึงควรเผื่อเวลา")
