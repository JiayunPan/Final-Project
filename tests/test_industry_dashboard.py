"""Tests for the industry funding dashboard."""

from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

import startup_api


PAGE = Path(__file__).resolve().parents[1] / "app" / "industries.py"
DATASET = PAGE.parents[1] / "data" / "startup_data.csv"
INDUSTRIES = [
    {
        "industry": "AI",
        "startup_count": 2,
        "funding_records": 2,
        "total_funding_musd": 20,
        "average_funding_musd": 10,
    },
    {
        "industry": "FinTech",
        "startup_count": 1,
        "funding_records": 1,
        "total_funding_musd": 15,
        "average_funding_musd": 15,
    },
    {
        "industry": "Gaming",
        "startup_count": 3,
        "funding_records": 0,
        "total_funding_musd": None,
        "average_funding_musd": None,
    },
]


def mock_api(monkeypatch, data):
    def get(url, timeout):
        return httpx.Response(200, json={"data": data}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)


def test_rankings_and_missing_funding(monkeypatch):
    mock_api(monkeypatch, INDUSTRIES)
    page = AppTest.from_file(str(PAGE)).run()

    assert not page.exception
    assert page.dataframe[0].value["Industry"].tolist() == ["AI", "FinTech"]

    page.selectbox[0].set_value("Average funding (M USD)").run()
    assert page.dataframe[0].value["Industry"].tolist() == ["FinTech", "AI"]

    page.selectbox[0].set_value("Startups").run()
    page.slider[0].set_value(2).run()
    assert page.dataframe[0].value["Industry"].tolist() == ["Gaming", "AI"]


def test_empty_and_single_industry(monkeypatch):
    mock_api(monkeypatch, [])
    page = AppTest.from_file(str(PAGE)).run()
    assert not page.exception
    assert "No startup data is loaded" in page.info[0].value

    mock_api(monkeypatch, [INDUSTRIES[0]])
    page = AppTest.from_file(str(PAGE)).run()
    assert not page.exception
    assert page.dataframe[0].value["Industry"].tolist() == ["AI"]


def test_api_connection_error_is_shown(monkeypatch):
    def unavailable(url, timeout):
        raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(httpx, "get", unavailable)
    page = AppTest.from_file(str(PAGE)).run()
    assert not page.exception
    assert "Could not load industry data" in page.error[0].value


def test_dashboard_with_uploaded_dataset(tmp_path, monkeypatch):
    monkeypatch.setattr(startup_api, "DATABASE_PATH", tmp_path / "startups.db")
    with TestClient(startup_api.app) as client:
        with DATASET.open("rb") as dataset:
            response = client.post(
                "/startups/upload", files={"file": ("startups.csv", dataset, "text/csv")}
            )
        assert response.status_code == 200
        summary = client.get("/industries").json()["data"]
        assert sum(row["startup_count"] for row in summary) == response.json()["rows_after"]
        mock_api(monkeypatch, summary)

        page = AppTest.from_file(str(PAGE)).run()
        assert not page.exception
        assert page.dataframe[0].value["Industry"].tolist() == [
            row["industry"] for row in summary[:10]
        ]
