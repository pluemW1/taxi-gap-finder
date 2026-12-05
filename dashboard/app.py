import streamlit as st

from shared import GOLD, read

st.set_page_config(page_title="Taxi Gap Finder · Bangkok", layout="wide")
page = st.navigation([
    st.Page("pages/1_Overview.py", title="Overview", default=True),
    st.Page("pages/2_Taxi_Gap_Map.py", title="Taxi Gap Map"),
    st.Page("pages/3_Camera_Drilldown.py", title="Camera Drilldown"),
    st.Page("pages/4_What_Attracts_Taxis.py", title="What attracts taxis"),
    st.Page("pages/6_When_To_Go.py", title="When to go"),
    st.Page("pages/7_Weekday_and_Rain.py", title="Weekday & rain"),
    st.Page("pages/5_Data_Quality.py", title="Data Quality"),
])
has_mock = False
for table in ("camera_hour", "gap_scores", "camera_features"):
    path = GOLD / f"{table}.parquet"
    if not path.is_file():
        st.error(f"ยังไม่มี {path.name} · สร้างข้อมูลสาธิตด้วย python src/make_mock_data.py")
        st.stop()
    frame = read(path)
    if "is_mock" in frame and frame["is_mock"].any():
        has_mock = True
if has_mock:
    st.warning("MOCK DATA · กำลังแสดงข้อมูลจำลองของ pipeline")
page.run()
