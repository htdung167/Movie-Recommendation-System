import streamlit as st
import requests
import pandas as pd

API_URL = "http://localhost:8000"

st.set_page_config(page_title="Movie Recommender", layout="wide")
st.title("🎬 Movie Recommendation")

with st.sidebar:
    st.header("Thông tin người dùng")
    user_id = st.number_input("Nhập User ID của bạn", min_value=1, value=1)
    
    if st.button("Lấy gợi ý"):
        st.session_state['refresh'] = True

st.subheader(f"Gợi ý cho User ID: {user_id}")

try:
    resp = requests.get(f"{API_URL}/recommend/{user_id}")
    if resp.status_code == 200:
        data = resp.json()
        recs = data.get("recommendations", [])
        
        if recs:
            col1, col2 = st.columns(2)
            
            realtime_recs = [r for r in recs if "Real-time" in r.get("reason", "")]
            batch_recs = [r for r in recs if "Batch" in r.get("reason", "")]
            
            with col1:
                st.info("🔥 Real-time / Trending (Speed Layer)")
                if realtime_recs:
                    for item in realtime_recs:
                        st.write(f"**{item['title']}**")
                        st.caption(f"Reason: {item['reason']}")
                else:
                    st.write("Chưa có dữ liệu hot.")

            with col2:
                st.success("🤖 Cá nhân hóa (Batch Layer)")
                if batch_recs:
                    for item in batch_recs[:10]:
                        st.write(f"**{item['title']}** (Score: {item.get('score', 'N/A')})")
                else:
                    st.write("User mới, chưa có lịch sử.")
        else:
            st.warning("Không có gợi ý nào.")
    else:
        st.error("Lỗi kết nối API.")

except Exception as e:
    st.error(f"Server Error: {e}")

st.markdown("---")

st.subheader("⚡ Giả lập hành vi Real-time")
st.write("Hãy thử Rate một bộ phim, hệ thống Speed Layer sẽ cập nhật ngay lập tức.")

c1, c2, c3 = st.columns(3)
with c1:
    movie_id_input = st.number_input("Movie ID", min_value=1, value=1)
with c2:
    rating_input = st.slider("Rating", 0.5, 5.0, 5.0)
with c3:
    st.write("")
    st.write("")
    if st.button("Gửi Rating"):
        payload = {"user_id": user_id, "movie_id": movie_id_input, "rating": rating_input}
        r = requests.post(f"{API_URL}/rate", json=payload)
        if r.status_code == 200:
            st.toast("✅ Đã gửi rating tới Kafka!")
        else:
            st.error("Gửi thất bại.")