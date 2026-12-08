"""Outcome profiling page. It only talks to the startup API."""

import os

import altair as alt
import httpx
import pandas as pd
import streamlit as st


API_CANDIDATES = [
    "http://127.0.0.1:8000",
    "http://127.0.0.1:8001",
    "http://127.0.0.1:8002",
]


def running_api():
    """Return the API address that is actually answering.

    STARTUP_API_URL wins when it is set. Otherwise the first of ports 8000,
    8001, and 8002 whose /health responds is used.
    """
    chosen = os.environ.get("STARTUP_API_URL")
    if chosen:
        return chosen
    for base in API_CANDIDATES:
        try:
            response = httpx.get(f"{base}/health", timeout=0.4)
            if response.status_code == 200:
                return base
        except httpx.HTTPError:
            continue
    return API_CANDIDATES[0]
MIN_FUNDING = 1.0
COLORS = {
    "Private": "#f5a524",
    "Acquired": "#4c8dff",
    "IPO": "#3dd6c6",
    "Not profitable": "#f5a524",
    "Profitable": "#3dd68c",
}
EXIT_ORDER = ["Private", "Acquired", "IPO"]
PROFIT_ORDER = ["Not profitable", "Profitable"]


st.set_page_config(page_title="Outcome profiling", layout="wide")
st.markdown(
    """
    <style>
    .block-container {padding-top: 2.2rem; max-width: 1100px;}
    .group-card {
        background: #141821;
        border: 1px solid #2a3142;
        border-radius: 12px;
        padding: 1.1rem 1.2rem 0.4rem;
        min-height: 430px;
    }
    .group-title {font-size: 1.35rem; font-weight: 700; margin: 0;}
    .group-count {color: #9aa3b5; font-size: 0.95rem; margin-left: 0.45rem;}
    .metric-label {color: #9aa3b5; font-size: 0.82rem; margin: 0.9rem 0 0.15rem;}
    .metric-value {font-size: 1.8rem; font-weight: 700; line-height: 1.1;}
    .delta {font-size: 0.85rem; margin-top: 0.15rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


def api_get(base_url, path, params=None):
    """Send one GET request and return the JSON body."""
    clean = {key: value for key, value in (params or {}).items() if value is not None}
    response = httpx.get(f"{base_url.rstrip('/')}{path}", params=clean, timeout=10)
    response.raise_for_status()
    return response.json()


def group_name(dimension, row):
    """Turn the split column into the label printed on a card."""
    if dimension == "profitable":
        return "Profitable" if row.get("profitable") == 1 else "Not profitable"
    return row.get("exit_status") or "Unknown"


def reference_name(dimension):
    """The card every other group is compared with."""
    return "Not profitable" if dimension == "profitable" else "Private"


def money(value):
    return "—" if value is None else f"${value:,.1f}M"


def multiple(value):
    return "—" if value is None else f"{value:.2f}×"


def people(value):
    return "—" if value is None else f"{value:,.0f}"


def percent_line(value, baseline, baseline_name):
    """Describe how far this median sits from the reference group."""
    if value is None or baseline in (None, 0):
        return ""
    percent = (value - baseline) / abs(baseline) * 100
    color = "#3dd68c" if percent >= 0 else "#f0a35e"
    sign = "+" if percent > 0 else ""
    return (
        f"<div class='delta' style='color:{color}'>"
        f"{sign}{percent:.0f}% vs {baseline_name.lower()}</div>"
    )


def metric_block(label, display, value, baseline, baseline_name, show_delta):
    delta = percent_line(value, baseline, baseline_name) if show_delta else ""
    return (
        f"<div class='metric-label'>{label}</div>"
        f"<div class='metric-value'>{display}</div>"
        f"{delta}"
    )


def render_card(row, dimension, baselines):
    """One outcome group: count, medians, and the gap versus the reference group."""
    name = group_name(dimension, row)
    compared_with = reference_name(dimension)
    color = COLORS.get(name, "#f4f6fb")
    is_reference = name == compared_with
    funding = row.get("median_funding_musd")
    valuation = row.get("median_valuation_musd")
    valuation_multiple = row.get("median_valuation_multiple")
    revenue_multiple = row.get("median_revenue_multiple")
    employees = row.get("median_employees")
    body = "".join(
        [
            metric_block("Median funding", money(funding), funding, baselines["funding"], compared_with, not is_reference),
            metric_block("Median valuation", money(valuation), valuation, baselines["valuation"], compared_with, not is_reference),
            metric_block(
                "Valuation multiple",
                multiple(valuation_multiple),
                valuation_multiple,
                baselines["valuation_multiple"],
                compared_with,
                not is_reference,
            ),
            metric_block(
                "Revenue multiple",
                multiple(revenue_multiple),
                revenue_multiple,
                baselines["revenue_multiple"],
                compared_with,
                not is_reference,
            ),
            metric_block(
                "Median employees",
                people(employees),
                employees,
                baselines["employees"],
                compared_with,
                not is_reference,
            ),
        ]
    )
    st.markdown(
        "<div class='group-card'>"
        f"<span style='color:{color}'>●</span> "
        f"<span class='group-title'>{name}</span>"
        f"<span class='group-count'>n = {row.get('startup_count', 0)}</span>"
        f"{body}</div>",
        unsafe_allow_html=True,
    )


def render_scatter(points, dimension):
    """Log-log plot of funding against valuation, colored by the selected outcome."""
    frame = pd.DataFrame(points)
    if frame.empty:
        st.info("No startups to plot for this industry.")
        return
    frame = frame[(frame["funding_amount_musd"] > 0) & (frame["valuation_musd"] > 0)].copy()
    if frame.empty:
        st.info("This industry has no companies with funding and valuation above zero.")
        return
    frame["outcome"] = frame.apply(lambda row: group_name(dimension, row), axis=1)
    present = [name for name in (PROFIT_ORDER if dimension == "profitable" else EXIT_ORDER) if name in set(frame["outcome"])]
    chart = (
        alt.Chart(frame)
        .mark_circle(size=70, opacity=0.85)
        .encode(
            x=alt.X("funding_amount_musd:Q", scale=alt.Scale(type="log"), title="Funding (M USD)"),
            y=alt.Y("valuation_musd:Q", scale=alt.Scale(type="log"), title="Valuation (M USD)"),
            color=alt.Color(
                "outcome:N",
                scale=alt.Scale(domain=present, range=[COLORS[name] for name in present]),
                title="Outcome",
            ),
            tooltip=[
                "startup_name:N",
                "industry:N",
                "outcome:N",
                alt.Tooltip("funding_amount_musd:Q", title="Funding (M USD)", format=".2f"),
                alt.Tooltip("valuation_musd:Q", title="Valuation (M USD)", format=".2f"),
            ],
        )
        .properties(height=420)
    )
    st.altair_chart(chart, use_container_width=True)


st.title("Which Startups Turn Funding Into Value?")
st.caption("Comparing Startups by Outcome: Funding, Valuation, and Value per Dollar Raised")
st.caption("Pick an outcome to group by, filter to an industry, and compare what each group raised, what it's worth, and how much value it produced per dollar of funding.")

if "api_url" not in st.session_state:
    st.session_state.api_url = running_api()

with st.sidebar:
    api_url = st.text_input("API address", key="api_url")

try:
    industry_rows = api_get(api_url, "/industries").get("data", [])
except httpx.HTTPError as error:
    st.error(f"The API is not reachable at {api_url}. Start it, then reload this page. {error}")
    st.stop()

industry_names = sorted(row["industry"] for row in industry_rows if row.get("industry"))
split_label = st.selectbox("Split by", ["Exit status", "Profitable"])
industry_label = st.selectbox("Industry", ["All industries", *industry_names])
dimension = "exit_status" if split_label == "Exit status" else "profitable"
industry = None if industry_label == "All industries" else industry_label

try:
    comparison = api_get(api_url, "/outcomes/compare", {"dimension": dimension, "industry": industry})
    companies = api_get(api_url, "/startups", {"industry": industry, "limit": 5000}).get("data", [])
    ranking = api_get(
        api_url,
        "/startups/efficiency",
        {"industry": industry, "limit": 10, "min_funding": MIN_FUNDING},
    ).get("data", [])
except httpx.HTTPStatusError as error:
    detail = error.response.json().get("detail", error.response.text)
    st.error(detail)
    st.stop()
except httpx.HTTPError as error:
    st.error(f"The API request failed. {error}")
    st.stop()

groups = comparison.get("data", [])
order = PROFIT_ORDER if dimension == "profitable" else EXIT_ORDER
groups = sorted(groups, key=lambda row: order.index(group_name(dimension, row)) if group_name(dimension, row) in order else 99)
by_name = {group_name(dimension, row): row for row in groups}
reference = by_name.get(reference_name(dimension), {})
baselines = {
    "funding": reference.get("median_funding_musd"),
    "valuation": reference.get("median_valuation_musd"),
    "valuation_multiple": reference.get("median_valuation_multiple"),
    "revenue_multiple": reference.get("median_revenue_multiple"),
    "employees": reference.get("median_employees"),
}

st.divider()
st.subheader("Group Comparison")
st.caption("Median values for each outcome group. Medians rather than averages, because a handful of billion-dollar valuations would drag an average far above what a typical company in the group looks like.")
if not groups:
    st.info("No startups match this industry.")
else:
    columns = st.columns(len(groups))
    for column, row in zip(columns, groups):
        with column:
            render_card(row, dimension, baselines)

st.subheader("Funding vs. Valuation")
st.caption("Every company in the filtered set. Both axes are log-scaled because funding ranges from under $1M to over $200M — on a linear scale almost every point would collapse into the bottom-left corner. The dashed line is where valuation equals funding: anything above it is currently worth more than it raised.")
render_scatter(companies, dimension)
st.caption("Heavy overlap between the groups means funding size alone doesn't predict outcome.")

st.subheader("Top 10 by Capital Efficiency")
st.caption("Ranked by valuation divided by funding raised, not by size. Companies that raised under $5M are excluded, since a small denominator produces an inflated ratio that doesn't mean much.")
if not ranking:
    st.info("No company in this selection raised enough to enter the ranking.")
else:
    table = pd.DataFrame(ranking)[
        ["startup_name", "industry", "funding_amount_musd", "valuation_musd", "valuation_multiple", "exit_status", "profitable"]
    ]
    table.columns = [
        "Startup",
        "Industry",
        "Funding (M USD)",
        "Valuation (M USD)",
        "Valuation multiple",
        "Exit status",
        "Profitable",
    ]
    st.dataframe(table, use_container_width=True, hide_index=True)

st.info("**Limitations.** Valuation is an estimate at a point in time, not money anyone has actually received. The efficiency ratio ignores how long a company took to get there — a 5× over ten years isn't the same as a 5× over two. Medians describe the middle of each group and say nothing about the spread. And these are associations, not causes: nothing here shows that being capital-efficient is what made a company profitable.")
