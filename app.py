import streamlit as st
from streamlit_folium import st_folium
import folium
from folium.plugins import HeatMap
import pandas as pd
import requests
import time
from typing import List, Dict, Any, Optional, Tuple

# -------------------- Page Configuration --------------------
st.set_page_config(
    page_title="Raipur Flood Intelligence Dashboard",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -------------------- App Configuration & Data --------------------
API_KEY = "4aeb3e80bc4d6bb153a3c799a7627d7d"
RAIPUR_CENTER = (21.2514, 81.6296)
AUTO_REFRESH_INTERVAL_SECONDS = 600

SPOTS = [
    {"name": "Pandri Market", "lat": 21.251, "lon": 81.640, "elev": 285},
    {"name": "Telibandha Lake Road", "lat": 21.250, "lon": 81.620, "elev": 282},
    {"name": "Railway Station Area", "lat": 21.245, "lon": 81.635, "elev": 280},
    {"name": "Shankar Nagar", "lat": 21.260, "lon": 81.640, "elev": 287},
    {"name": "Jaistambh Chowk", "lat": 21.243, "lon": 81.629, "elev": 283},
    {"name": "Mowa Sector", "lat": 21.277, "lon": 81.608, "elev": 288},
    {"name": "Marine Drive", "lat": 21.238, "lon": 81.635, "elev": 281},
    {"name": "Naya Raipur", "lat": 21.155, "lon": 81.777, "elev": 305},
    {"name": "Santoshi Nagar", "lat": 21.222, "lon": 81.645, "elev": 284},
    {"name": "AIIMS Raipur", "lat": 21.213, "lon": 81.600, "elev": 295},
    {"name": "Magneto Mall", "lat": 21.235, "lon": 81.680, "elev": 286},
]

RISK_COLORS = {"Low": "#2ECC71", "Medium": "#F39C12", "High": "#E74C3C"}
RISK_WEIGHTS = {"Low": 1, "Medium": 2, "High": 3}

# -------------------- Helper Functions --------------------

@st.cache_data(ttl=600)
def get_live_rainfall(api_key: str) -> Optional[float]:
    if not api_key or api_key == "YOUR_API_KEY_HERE": return None
    url = f"https://api.openweathermap.org/data/2.5/weather?lat={RAIPUR_CENTER[0]}&lon={RAIPUR_CENTER[1]}&appid={api_key}&units=metric"
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        st.session_state.last_api_call_time = time.time()
        return data.get("rain", {}).get("1h", 0.0)
    except (requests.RequestException, KeyError):
        return None

def rule_risk(rain_mm: float, elev_m: float) -> str:
    score = (rain_mm / 10.0) - ((elev_m - 280) / 5.0)
    if score < 1: return "Low"
    if score < 3: return "Medium"
    return "High"

def compute_risks(spots: List[Dict[str, Any]], rain_mm: float) -> pd.DataFrame:
    data = [{"Location": s["name"], "Latitude": s["lat"], "Longitude": s["lon"],
             "Elevation (m)": s["elev"], "Risk": rule_risk(rain_mm, s["elev"])} for s in spots]
    return pd.DataFrame(data)

def create_map(df: pd.DataFrame, center_on: Optional[Dict[str, float]] = None) -> folium.Map:
    map_center = [center_on['lat'], center_on['lon']] if center_on else RAIPUR_CENTER
    zoom_level = 15 if center_on else 12
    m = folium.Map(location=map_center, zoom_start=zoom_level, tiles=None, keyboard=False)

    folium.TileLayer("OpenStreetMap", name="Normal View").add_to(m)
    folium.TileLayer("CartoDB dark_matter", name="Dark Mode").add_to(m)
    folium.TileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', attr='Esri', name='Satellite View').add_to(m)

    marker_group = folium.FeatureGroup(name="Risk Markers", show=True).add_to(m)
    for _, row in df.iterrows():
        popup_html = f"<div style='font-family: sans-serif; font-size: 14px;'><b>Location:</b> {row['Location']}<br><hr style='margin: 5px 0;'><b>Risk:</b> <span style='color: {RISK_COLORS[row['Risk']]}; font-weight: bold;'>{row['Risk']}</span></div>"
        folium.CircleMarker(
            location=[row['Latitude'], row['Longitude']], radius=8, color=RISK_COLORS[row['Risk']],
            fill=True, fill_opacity=0.8, popup=folium.Popup(popup_html, max_width=250)
        ).add_to(marker_group)

    heatmap_data = [[row['Latitude'], row['Longitude'], RISK_WEIGHTS[row['Risk']]] for _, row in df.iterrows()]
    HeatMap(heatmap_data, name="Risk Heatmap", show=False, radius=25, blur=20).add_to(m)
    folium.LayerControl().add_to(m)
    return m

# -------------------- Main App Logic & UI --------------------

if 'rainfall' not in st.session_state:
    with st.spinner('Fetching initial data...'):
        st.session_state.rainfall = get_live_rainfall(API_KEY) or 10.0
        st.session_state.last_api_call_time = time.time()

current_time = time.time()
if current_time - st.session_state.get('last_api_call_time', 0) > AUTO_REFRESH_INTERVAL_SECONDS:
    live_rain = get_live_rainfall(API_KEY)
    if live_rain is not None:
        st.session_state.rainfall = live_rain
        st.toast(f"🌦️ Auto-refreshed: {live_rain:.2f} mm/hr")

with st.sidebar:
    st.image("https://www.freeiconspng.com/uploads/weather-icon-png-16.png", width=100)
    st.title("Controls")
    st.header("🌦️ Live Data")
    if st.button("Refresh Now"):
        with st.spinner("Fetching..."):
            live_rain = get_live_rainfall(API_KEY)
            if live_rain is not None:
                st.session_state.rainfall = live_rain
                st.success(f"Updated: {live_rain:.2f} mm/hr")
            else: st.error("Could not fetch data.")
    
    st.header("🛠️ Manual Scenario")
    def update_rainfall():
        if 'rain_slider' in st.session_state and st.session_state.rain_slider != st.session_state.rainfall:
            st.session_state.rainfall = st.session_state.rain_slider
        elif 'rain_input' in st.session_state and st.session_state.rain_input != st.session_state.rainfall:
            st.session_state.rainfall = st.session_state.rain_input

    st.number_input("Rainfall (mm/hr)", 0.0, 200.0, step=1.0, key='rain_input', on_change=update_rainfall, value=st.session_state.rainfall)
    st.slider("Rainfall (mm/hr)", 0.0, 200.0, key='rain_slider', on_change=update_rainfall, value=st.session_state.rainfall)
    
    st.header("🔍 Location Search")
    spot_names = ["- Center on Raipur -"] + [s['name'] for s in SPOTS]
    selected_spot_name = st.selectbox("Find a location:", spot_names)

# --- Main Dashboard ---
st.title("🌊 Raipur Flood Intelligence Dashboard")
st.markdown("An interactive tool to assess and visualize real-time flood risk across key locations in Raipur.")

risk_df = compute_risks(SPOTS, st.session_state.rainfall)
risk_counts = risk_df['Risk'].value_counts()

st.header(f"Current Risk Assessment for {st.session_state.rainfall:.2f} mm/hr")
col1, col2, col3 = st.columns(3)
col1.metric("🔴 High Risk Zones", risk_counts.get("High", 0))
col2.metric("🟠 Medium Risk Zones", risk_counts.get("Medium", 0))
col3.metric("🟢 Low Risk Zones", risk_counts.get("Low", 0))

center_location = next((spot for spot in SPOTS if spot["name"] == selected_spot_name), None)
folium_map = create_map(risk_df, center_on=center_location)
st_folium(folium_map, use_container_width=True, height=500)

st.header("Risk Data Overview")
st.bar_chart(risk_counts)

with st.expander("View Raw Risk Data Table"):
    st.dataframe(risk_df, use_container_width=True)

st.caption("A Hackathon Project | Data from OpenWeatherMap")

