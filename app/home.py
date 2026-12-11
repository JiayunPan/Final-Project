import os
import httpx
import pandas as pd
import streamlit as st

st.title("Startup Funding Dashboard")

st.write("Explore startups, compare financial performance, and discover industry trends and relationships to support investment research.")

st.caption("Use the sidebar to explore detailed analyses.")

api_url = os.environ.get("STARTUP_API_URL", "http://127.0.0.1:8000")

try:
    response = httpx.get(
        f"{api_url}/startups",
        params = {"limit": 5000},
        timeout = 10
    )
    response.raise_for_status()
    df = pd.DataFrame(response.json()["data"])

except httpx.HTTPError:
    st.error("Could not load startup data from the API.")
    st.stop()

if df.empty:
    st.info("No startup data available.")
    st.stop()

# Dataset overview
col1, col2, col3 = st.columns(3)

col1.metric("Startups", len(df))
col2.metric("Industries", df["industry"].nunique())
col3.metric("Regions", df["region"].nunique())

st.divider()

# Startup search
st.subheader("Explore Startups")

search = st.text_input("Search by company name")

filtered_df = df[
    df["startup_name"].str.contains(
        search, case = False, regex = False, na = False
    )
]

st.caption(f"Showing {len(filtered_df)} of {len(df)} startups")

st.dataframe(
    filtered_df[[
        "startup_name",
        "industry",
        "region",
        "funding_amount_musd",
        "valuation_musd",
        "exit_status"
    ]].rename(columns={
        "startup_name": "Startup",
        "industry": "Industry",
        "region": "Region",
        "funding_amount_musd": "Funding (M USD)",
        "valuation_musd": "Valuation (M USD)",
        "exit_status": "Exit Status"
    }),
    hide_index = True,
    height = 400
)
