"""Tests for the startup dataset adapter and API."""

import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import startup_api
from data_pipeline.startup_processing import prepare_startups, summarize_industries


CSV = """Startup Name,Industry,Funding Rounds,Funding Amount (M USD),Valuation (M USD),Revenue (M USD),Employees,Market Share (%),Profitable,Year Founded,Region,Exit Status
Alpha,AI,2,10,30,4,50,5,1,2020,Europe,Private
Beta,AI,1,5,15,2,20,2,0,2021,Asia,Acquired
Gamma,FinTech,3,20,80,7,90,3,1,2019,Europe,IPO
Alpha,AI,2,10,30,4,50,5,1,2020,Europe,Private
"""


@pytest.fixture
def startup_client(tmp_path, monkeypatch):
    monkeypatch.setattr(startup_api, "DATABASE_PATH", tmp_path / "startups.db")
    with TestClient(startup_api.app) as client:
        yield client


def test_cleaning_and_industry_summary():
    data = prepare_startups(pd.read_csv(io.StringIO(CSV)))
    assert len(data) == 3
    assert data.loc[0, "startup_name"] == "Alpha"
    summary = summarize_industries(data).set_index("industry")
    assert summary.loc["AI", "startup_count"] == 2
    assert summary.loc["AI", "total_funding_musd"] == 15
    assert summary.loc["FinTech", "total_funding_musd"] == 20


def test_missing_funding_is_not_counted_as_zero():
    data = pd.read_csv(io.StringIO(CSV))
    data.loc[data["Industry"] == "FinTech", "Funding Amount (M USD)"] = float("nan")
    summary = summarize_industries(prepare_startups(data)).set_index("industry")
    assert summary.loc["FinTech", "funding_records"] == 0
    assert pd.isna(summary.loc["FinTech", "total_funding_musd"])


def test_upload_filter_and_summary(startup_client):
    response = startup_client.post(
        "/startups/upload", files={"file": ("startups.csv", CSV, "text/csv")}
    )
    assert response.status_code == 200
    assert response.json()["rows_after"] == 3
    response = startup_client.get("/startups", params={"industry": "ai", "limit": 1})
    assert response.json()["total_rows"] == 2
    assert len(response.json()["data"]) == 1
    summary = startup_client.get("/industries").json()["data"]
    assert summary[0]["industry"] == "FinTech"
    assert summary[0]["total_funding_musd"] == 20


def test_invalid_upload_keeps_previous_data(startup_client):
    startup_client.post("/startups/upload", files={"file": ("startups.csv", CSV, "text/csv")})
    invalid = CSV.replace("Alpha,AI,2,10,", "Alpha,AI,2,invalid,")
    response = startup_client.post(
        "/startups/upload", files={"file": ("bad.csv", invalid, "text/csv")}
    )
    assert response.status_code == 400
    assert startup_client.get("/startups").json()["total_rows"] == 3


def test_missing_required_column_is_rejected():
    data = pd.read_csv(io.StringIO(CSV)).drop(columns="Industry")
    with pytest.raises(ValueError, match="Industry"):
        prepare_startups(data)