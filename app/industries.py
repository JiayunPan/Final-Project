"""Compare startup funding across industries using the startup API."""

import os

import httpx
import pandas as pd
import streamlit as st


st.set_page_config(page_title="Industry funding", layout="wide")
st.title("Startup funding by industry")
st.caption(
    "Compare the industries represented in the dataset by funding and startup count."
)

api_url = st.sidebar.text_input(
    "API address", value=os.environ.get("STARTUP_API_URL", "http://127.0.0.1:8000")
)

try:
    response = httpx.get(f"{api_url.rstrip('/')}/industries", timeout=10)
    response.raise_for_status()
    industries = response.json()["data"]
except (httpx.HTTPError, httpx.InvalidURL) as error:
    st.error(f"Could not load industry data from the API: {error}")
    st.stop()
except (ValueError, KeyError, TypeError) as error:
    st.error(f"The API returned an invalid industry response: {error}")
    st.stop()

if not industries:
    st.info("No startup data is loaded. Upload the CSV through the API first.")
    st.stop()

data = pd.DataFrame(industries).rename(
    columns={
        "industry": "Industry",
        "startup_count": "Startups",
        "funding_records": "Startups with funding data",
        "total_funding_musd": "Total funding (M USD)",
        "average_funding_musd": "Average funding (M USD)",
    }
)
required_columns = [
    "Industry",
    "Startups",
    "Startups with funding data",
    "Total funding (M USD)",
    "Average funding (M USD)",
]
if not all(column in data.columns for column in required_columns):
    st.error("The API returned an invalid industry response: missing summary columns.")
    st.stop()
data = data[required_columns]

metric = st.selectbox(
    "Rank industries by",
    ["Total funding (M USD)", "Average funding (M USD)", "Startups"],
)
count = 1
if len(data) > 1:
    count = st.slider("Number of industries", 1, len(data), min(10, len(data)))

ranked = data.dropna(subset=[metric]).sort_values(
    [metric, "Industry"], ascending=[False, True]
).head(count)

if ranked.empty:
    st.info("No industries have data for this measure.")
else:
    st.bar_chart(ranked.set_index("Industry")[[metric]])
    st.dataframe(ranked.reset_index(drop=True), hide_index=True)

st.caption(
    "Funding is in millions of US dollars. Startups with missing funding are "
    "excluded from funding totals and averages; the funding-data count shows "
    "how many are included. Results describe this dataset, not investment returns."
)
