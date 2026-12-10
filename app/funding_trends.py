"""Show startup funding trends by founding year using the startup API."""

import os

import httpx
import pandas as pd
import streamlit as st


st.set_page_config(page_title="Funding trends", layout="wide")
st.title("Startup funding trends by founding year")
st.caption(
    "Total funding and number of startups per founding year (vintage view). "
    "The dataset has no funding date, so the time axis is the founding year."
)

api_url = st.sidebar.text_input(
    "API address", value=os.environ.get("STARTUP_API_URL", "http://127.0.0.1:8000")
).rstrip("/")

# Fetch the filter options from the dataset so they adapt to new data.
try:
    options = httpx.get(f"{api_url}/startups/options", timeout=10).json()
    industries = ["All"] + list(options.get("industries", []))
    regions = ["All"] + list(options.get("regions", []))
except (httpx.HTTPError, httpx.InvalidURL, ValueError):
    industries, regions = ["All"], ["All"]

col1, col2 = st.columns(2)
industry = col1.selectbox("Industry", industries)
region = col2.selectbox("Region", regions)

params = {}
if industry != "All":
    params["industry"] = industry
if region != "All":
    params["region"] = region

try:
    response = httpx.get(f"{api_url}/funding/trends", params=params, timeout=10)
    response.raise_for_status()
    payload = response.json()
except (httpx.HTTPError, httpx.InvalidURL) as error:
    st.error(f"Could not load funding data from the API: {error}")
    st.stop()
except (ValueError, KeyError, TypeError) as error:
    st.error(f"The API returned an invalid response: {error}")
    st.stop()

rows = payload["data"]
if not rows:
    st.info("No startup data for this filter. Upload the CSV through the API, "
            "or try a different filter.")
    st.stop()

data = pd.DataFrame(rows).rename(
    columns={
        "year_founded": "Year founded",
        "startup_count": "Startups",
        "total_funding_musd": "Total funding (M USD)",
        "average_funding_musd": "Average funding (M USD)",
    }
).set_index("Year founded")

st.subheader("Total funding by founding year (M USD)")
st.line_chart(data["Total funding (M USD)"])

st.subheader("Number of startups by founding year")
st.bar_chart(data["Startups"])

st.subheader("Details")
st.dataframe(data.reset_index(), hide_index=True)

st.caption(
    f"Served from cache: {payload.get('cached', False)}. "
    "Funding is in millions of US dollars."
)
