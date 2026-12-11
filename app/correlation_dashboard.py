import os

import httpx
import pandas as pd
import streamlit as st
import plotly.express as px

st.set_page_config(page_title = "Startup Relationship Analysis", layout = "wide")

st.title("Startup Relationship Analysis")

st.caption("Explore financial relationships and discover companies with similar characteristics.")

api_url = os.environ.get("STARTUP_API_URL", "http://127.0.0.1:8000")

# Retrieve startup data
try:
    response = httpx.get(
        f"{api_url.rstrip('/')}/startups",
        params = {"limit": 5000},
        timeout = 10
    )
    response.raise_for_status()
    df = pd.DataFrame(response.json()["data"])

except httpx.HTTPError:
    st.error("Unable to connect to the Startup API.")
    st.stop()

if df.empty:
    st.info("No startup data available.")
    st.stop()


# Industry and region filters
st.subheader("Filters")

col1, col2 = st.columns(2)

with col1:
    industry = st.selectbox(
        "Industry",
        ["All"] + sorted(df["industry"].dropna().unique().tolist())
    )

with col2:
    region = st.selectbox(
        "Region",
        ["All"] + sorted(df["region"].dropna().unique().tolist())
    )


text_labels = {
    "funding_rounds": "Funding Rounds",
    "funding_amount_musd": "Funding Amount (M USD)",
    "valuation_musd": "Valuation (M USD)",
    "revenue_musd": "Revenue (M USD)",
    "employees": "Employees",
    "market_share_pct": "Market Share (%)",
    "profitable": "Profitability",
    "year_founded": "Year Founded"
}


# Variable selection
selected_columns = st.multiselect(
    "Select characteristics to compare",
    options = list(text_labels.keys()),
    default = list(text_labels.keys()),
    format_func = lambda column: text_labels[column]
)

if len(selected_columns) < 2:
    st.warning("Please select at least two variables.")
    st.stop()

# Retrieve correlation matrix
try:
    response = httpx.get(
        f"{api_url.rstrip('/')}/correlation",
        params = {
            "columns": selected_columns,
            "industry": industry,
            "region": region
        },
        timeout = 10
    )

    response.raise_for_status()
    correlation_result = response.json()

except httpx.HTTPStatusError as error:
    st.error(error.response.json()["detail"])
    st.stop()

except httpx.HTTPError:
    st.error("Unable to connect to the Startup API.")
    st.stop()

correlation_matrix = pd.DataFrame(
    correlation_result["correlation"],
    index = correlation_result["columns"],
    columns = correlation_result["columns"],
    dtype = float
)

correlation_matrix = correlation_matrix.rename(
    index = text_labels,
    columns = text_labels
)


# Heatmap 
st.header("Correlation Analysis")

st.caption("Explore the strength and direction of relationships between startup characteristics.")

st.metric("Companies analyzed", correlation_result["company_count"])

fig = px.imshow(
    correlation_matrix,
    text_auto=".2f",
    color_continuous_scale = "RdYlGn",
    zmin = -1,
    zmax = 1,
    aspect = "auto",
    labels = {"color": "Correlation"}
)

st.plotly_chart(fig, use_container_width = True)

# Heatmap Caption:
st.caption(
    "Green indicates that two variables tend to increase together, "
    "red indicates that they tend to move in opposite directions, "
    "and yellow indicates little or no linear relationship. "
    "Correlation does not imply causation."
)

# Scatterplot
st.header("Explore Variable Relationships")

st.caption("Compare two startup characteristics and explore individual companies.")

scatter_data = pd.DataFrame(correlation_result["data"])

col1, col2 = st.columns(2)

with col1:
    x_variable = st.selectbox(
        "X-axis",
        options = selected_columns,
        format_func = lambda column: text_labels[column]
    )

with col2:
    y_variable = st.selectbox(
        "Y-axis",
        options = selected_columns,
        index = 1,
        format_func = lambda column: text_labels[column]
    )

if x_variable == y_variable:
    st.warning("Please select two different variables.")

else:
    scatter_fig = px.scatter(
        scatter_data,
        x = x_variable,
        y = y_variable,
        color = "industry",
        hover_name = "startup_name",
        hover_data = ["region"],
        labels = text_labels
    )

    st.plotly_chart(scatter_fig, use_container_width = True)


# --------------------------Second relationship feature------------------------

# Clustering
st.header("Startup Peer Group Analysis")

st.caption(
    "Discover groups of startups with similar financial "
    "and operational characteristics."
)

cluster_columns = st.multiselect(
    "Group companies by",
    options = list(text_labels.keys()),
    default = ["funding_amount_musd", "valuation_musd"],
    format_func = lambda column: text_labels[column]
)

k = st.slider(
    "Number of groups",
    min_value = 2,
    max_value = 8,
    value = 4
)

if len(cluster_columns) < 2:
    st.warning("Please select at least two variables.")
    st.stop()


# Retrieve clustering results
try:
    response = httpx.get(
        f"{api_url.rstrip('/')}/clustering",
        params = {
            "columns": cluster_columns,
            "industry": industry,
            "region": region,
            "k": k
        },
        timeout = 10
    )

    response.raise_for_status()
    cluster_result = response.json()

except httpx.HTTPStatusError as error:
    st.error(error.response.json()["detail"])
    st.stop()

except httpx.HTTPError:
    st.error("Unable to connect to the Startup API.")
    st.stop()

cluster_data = pd.DataFrame(cluster_result["data"])

cluster_data["Cluster"] = cluster_data["Cluster"].astype(str)

if len(cluster_columns) == 2:
    cluster_x = cluster_columns[0]
    cluster_y = cluster_columns[1]

else:
    col1, col2 = st.columns(2)

    with col1:
        cluster_x = st.selectbox(
            "Peer group X-axis",
            options = cluster_columns,
            format_func = lambda column: text_labels[column]
        )

    with col2:
        cluster_y = st.selectbox(
            "Peer group Y-axis",
            options = cluster_columns,
            index = 1,
            format_func = lambda column: text_labels[column]
        )

# Cluster scatterplot
if cluster_x == cluster_y:
    st.warning("Please select two different variables.")

else:
    cluster_fig = px.scatter(
        cluster_data,
        x = cluster_x,
        y = cluster_y,
        color = "Cluster",
        hover_name = "startup_name",
        hover_data = ["industry", "region"],
        labels = text_labels
    )

    cluster_fig.update_layout(
        legend_title_text = "Peer Group"
    )

    st.plotly_chart(cluster_fig, use_container_width = True)

st.caption(
    "Each color represents a group of similar startups identified "
    "using K-means clustering. The graph displays two of the "
    "selected variables."
)


score = cluster_result["silhouette_score"]

if score is not None:
    st.metric("Group Separation Quality", f"{score:.3f}")
else:
    st.info("Group separation quality is unavailable.")

st.caption(
    "Scores range from -1 to 1. Higher scores indicate "
    "more clearly separated groups."
)

st.subheader("Average Group Characteristics")

cluster_summary = pd.DataFrame(cluster_result["summary"])

cluster_summary = cluster_summary.rename(
    columns = text_labels
)

cluster_summary = cluster_summary.rename(
    columns = {"Cluster": "Peer Group"}
)

st.dataframe(
    cluster_summary.round(2),
    hide_index = True
)

st.caption(
    "Peer groups represent companies with similar characteristics, "
    "not rankings of investment potential."
)