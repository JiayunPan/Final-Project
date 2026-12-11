"""Tests for the outcome profiling dashboard."""

from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

import startup_api


PAGE = Path(__file__).resolve().parents[1] / "app" / "outcomes.py"
DATASET = PAGE.parents[1] / "data" / "startup_data.csv"
INDUSTRIES = [
    {"industry": "AI", "startup_count": 2, "funding_records": 2, "total_funding_musd": 15, "average_funding_musd": 7.5},
    {"industry": "FinTech", "startup_count": 1, "funding_records": 1, "total_funding_musd": 20, "average_funding_musd": 20},
]
EXIT_GROUPS = [
    {"exit_status": "Acquired", "startup_count": 1, "median_funding_musd": 20, "median_valuation_musd": 80, "median_valuation_multiple": 4, "median_revenue_multiple": 0.35, "median_employees": 90},
    {"exit_status": "Private", "startup_count": 2, "median_funding_musd": 10, "median_valuation_musd": 30, "median_valuation_multiple": 3, "median_revenue_multiple": 0.4, "median_employees": 50},
    {"exit_status": "IPO", "startup_count": 1, "median_funding_musd": 5, "median_valuation_musd": 15, "median_valuation_multiple": 3, "median_revenue_multiple": 0.4, "median_employees": 20},
]
PROFIT_GROUPS = [
    {"profitable": 0, "startup_count": 1, "median_funding_musd": 5, "median_valuation_musd": 15, "median_valuation_multiple": 3, "median_revenue_multiple": 0.4, "median_employees": 20},
    {"profitable": 1, "startup_count": 2, "median_funding_musd": 15, "median_valuation_musd": 55, "median_valuation_multiple": 3.5, "median_revenue_multiple": 0.37, "median_employees": 70},
]
COMPANIES = [
    {"startup_name": "Alpha", "industry": "AI", "funding_amount_musd": 10, "valuation_musd": 30, "exit_status": "Private", "profitable": 1},
    {"startup_name": "Beta", "industry": "AI", "funding_amount_musd": 5, "valuation_musd": 15, "exit_status": "Acquired", "profitable": 0},
    {"startup_name": "Gamma", "industry": "FinTech", "funding_amount_musd": 20, "valuation_musd": 80, "exit_status": "IPO", "profitable": 1},
]
RANKING = [
    {"startup_name": "Gamma", "industry": "FinTech", "funding_amount_musd": 20, "valuation_musd": 80, "valuation_multiple": 4, "exit_status": "IPO", "profitable": 1},
    {"startup_name": "Alpha", "industry": "AI", "funding_amount_musd": 10, "valuation_musd": 30, "valuation_multiple": 3, "exit_status": "Private", "profitable": 1},
]


def mock_api(monkeypatch, industries, exit_groups, profit_groups, companies, ranking):
    """Answer the page's GET requests from the fixture rows.

    The efficiency path contains ``/startups``, so that route is matched
    before the company-list route.
    """
    def get(url, params=None, timeout=None):
        params = params or {}
        industry = params.get("industry")
        if url.endswith("/health"):
            payload = {"status": "ok", "version": "1.0.0"}
        elif url.endswith("/industries"):
            payload = {"data": industries}
        elif url.endswith("/outcomes/compare"):
            # The split-by widget sends dimension, and the two fixtures differ.
            groups = profit_groups if params.get("dimension") == "profitable" else exit_groups
            payload = {"data": groups, "dimension": params.get("dimension", "exit_status")}
        elif url.endswith("/startups/efficiency"):
            rows = [row for row in ranking if industry is None or row["industry"] == industry]
            payload = {"data": rows, "min_funding": params.get("min_funding", 1)}
        elif url.endswith("/startups"):
            rows = [row for row in companies if industry is None or row["industry"] == industry]
            payload = {"data": rows, "total_rows": len(rows)}
        else:
            payload = {"data": []}
        return httpx.Response(200, json=payload, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)


def cards(page):
    """Return the comparison-card HTML, skipping the page stylesheet.

    The stylesheet also contains the words ``group-card`` and ``group-title``.
    The rendered cards are the blocks that set ``class='group-title'``.
    """
    return [block.value for block in page.markdown if "class='group-title'" in block.value]


def test_groups_split_and_industry_filter(monkeypatch):
    """Cards follow the selected split, and the table follows the industry."""
    mock_api(monkeypatch, INDUSTRIES, EXIT_GROUPS, PROFIT_GROUPS, COMPANIES, RANKING)
    page = AppTest.from_file(str(PAGE)).run()

    assert not page.exception
    assert [block.value for block in page.subheader] == [
        "Group Comparison",
        "Funding vs. Valuation",
        "Top 10 by Capital Efficiency",
    ]
    # Private is the reference card. Acquired raised 20 versus Private's 10.
    assert "Private" in cards(page)[0]
    assert "n = 2" in cards(page)[0]
    assert "+100% vs private" in cards(page)[1]
    assert page.dataframe[0].value["Startup"].tolist() == ["Gamma", "Alpha"]

    page.selectbox[0].set_value("Profitable").run()
    assert not page.exception
    # Not profitable raised 5 and Profitable raised 15, so the gap is +200%.
    assert "Not profitable" in cards(page)[0]
    assert "Profitable" in cards(page)[1]
    assert "+200% vs not profitable" in cards(page)[1]

    page.selectbox[1].set_value("AI").run()
    assert not page.exception
    assert page.dataframe[0].value["Startup"].tolist() == ["Alpha"]
    assert page.dataframe[0].value["Industry"].tolist() == ["AI"]


def test_empty_and_single_outcome(monkeypatch):
    """An empty payload shows the empty states, and one group shows one card."""
    mock_api(monkeypatch, [], [], [], [], [])
    page = AppTest.from_file(str(PAGE)).run()
    assert not page.exception
    messages = [block.value for block in page.info]
    assert "No startups match this industry." in messages
    assert "No startups to plot for this industry." in messages
    assert "No company in this selection raised enough to enter the ranking." in messages
    assert page.dataframe == []

    # EXIT_GROUPS[1] is the Private row, and RANKING[1:] is Alpha only.
    mock_api(monkeypatch, INDUSTRIES[:1], [EXIT_GROUPS[1]], [], COMPANIES[:1], RANKING[1:])
    page = AppTest.from_file(str(PAGE)).run()
    assert not page.exception
    assert len(cards(page)) == 1
    assert "Private" in cards(page)[0]
    assert page.dataframe[0].value["Startup"].tolist() == ["Alpha"]


def test_api_connection_error_is_shown(monkeypatch):
    """A refused connection is shown on the page instead of raising."""
    def unavailable(url, params=None, timeout=None):
        raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(httpx, "get", unavailable)
    page = AppTest.from_file(str(PAGE)).run()
    assert not page.exception
    assert "The API is not reachable" in page.error[0].value


def test_dashboard_with_uploaded_dataset(tmp_path, monkeypatch):
    """Upload the real CSV, then show that ranking on the page.

    The database is a temporary file. After the API checks pass, page
    requests are forwarded to that same test client.
    """
    monkeypatch.setattr(startup_api, "DATABASE_PATH", tmp_path / "startups.db")
    with TestClient(startup_api.app) as client:
        with DATASET.open("rb") as dataset:
            response = client.post(
                "/startups/upload", files={"file": ("startups.csv", dataset, "text/csv")}
            )
        assert response.status_code == 200
        summary = client.get("/outcomes/compare", params={"dimension": "exit_status"}).json()["data"]
        ranking = client.get("/startups/efficiency", params={"limit": 10, "min_funding": 1}).json()["data"]
        # Every saved company has funding above zero, so each one is in a group.
        assert sum(row["startup_count"] for row in summary) == response.json()["rows_after"]
        assert [row["valuation_multiple"] for row in ranking] == sorted(
            (row["valuation_multiple"] for row in ranking), reverse=True
        )

        def get(url, params=None, timeout=None):
            api_response = client.get(httpx.URL(url).path, params=params)
            return httpx.Response(
                api_response.status_code,
                json=api_response.json(),
                request=httpx.Request("GET", url),
            )

        monkeypatch.setattr(httpx, "get", get)
        page = AppTest.from_file(str(PAGE)).run()
        assert not page.exception
        assert page.dataframe[0].value["Startup"].tolist() == [row["startup_name"] for row in ranking]
