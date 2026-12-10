"""Tests for the funding-trends feature (Jiayun Pan)."""

import io

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import startup_api
from data_pipeline.startup_processing import prepare_startups, summarize_funding_by_year


CSV = """Startup Name,Industry,Funding Rounds,Funding Amount (M USD),Valuation (M USD),Revenue (M USD),Employees,Market Share (%),Profitable,Year Founded,Region,Exit Status
Alpha,AI,2,10,30,4,50,5,1,2020,Europe,Private
Beta,AI,1,5,15,2,20,2,0,2021,Asia,Acquired
Gamma,FinTech,3,20,80,7,90,3,1,2019,Europe,IPO
"""


@pytest.fixture
def startup_client(tmp_path, monkeypatch):
    monkeypatch.setattr(startup_api, "DATABASE_PATH", tmp_path / "startups.db")
    startup_api._trends_cache.clear()
    with TestClient(startup_api.app) as client:
        yield client


def test_summary_groups_by_founding_year():
    data = prepare_startups(pd.read_csv(io.StringIO(CSV)))
    summary = summarize_funding_by_year(data).set_index("year_founded")
    assert summary.loc[2020, "startup_count"] == 1
    assert summary.loc[2020, "total_funding_musd"] == 10


def test_trends_endpoint_and_industry_filter(startup_client):
    startup_client.post("/startups/upload", files={"file": ("s.csv", CSV, "text/csv")})

    all_rows = startup_client.get("/funding/trends").json()["data"]
    assert len(all_rows) == 3
    assert set(all_rows[0]) >= {
        "year_founded", "startup_count", "total_funding_musd", "average_funding_musd",
    }

    ai_rows = startup_client.get("/funding/trends", params={"industry": "ai"}).json()["data"]
    ai_count = sum(row["startup_count"] for row in ai_rows)
    all_count = sum(row["startup_count"] for row in all_rows)
    assert 0 < ai_count < all_count


def test_options_come_from_the_dataset(startup_client):
    startup_client.post("/startups/upload", files={"file": ("s.csv", CSV, "text/csv")})
    options = startup_client.get("/startups/options").json()
    assert options["industries"] == ["AI", "FinTech"]
    assert options["regions"] == ["Asia", "Europe"]


def test_cache_is_cleared_when_new_data_is_uploaded(startup_client):
    startup_client.post("/startups/upload", files={"file": ("s.csv", CSV, "text/csv")})
    startup_client.get("/funding/trends")                      # miss -> fills cache
    assert startup_client.get("/funding/trends").json()["cached"] is True

    startup_client.post("/startups/upload", files={"file": ("s.csv", CSV, "text/csv")})
    # upload cleared the cache, so the next call recomputes
    assert startup_client.get("/funding/trends").json()["cached"] is False
