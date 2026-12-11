"""Startup dataset API, separate from the existing movie API."""

import io
import time
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Query, UploadFile

from data_pipeline.startup_processing import (
    STARTUP_COLUMNS,
    NUMERIC_COLUMNS,
    prepare_startups,
    summarize_funding_by_year,
    summarize_industries,
    summarize_outcomes,
)

from src.middleware import log_requests
from src.models import (
    EfficiencyResponse,
    HealthResponse,
    IndustryListResponse,
    OutcomeCompareResponse,
    StartupListResponse,
    StartupUploadResponse,
)

from data_pipeline.correlation_clustering import (
    calculate_correlation,
    perform_clustering,
    filter_companies,
)

app = FastAPI(title="Startup API", version="1.0.0")
app.middleware("http")(log_requests)
DATABASE_PATH = Path("data/startups.db")
COLUMNS = list(STARTUP_COLUMNS.values())

_trends_cache: dict = {}
TRENDS_TTL_SECONDS = 60


@contextmanager
def open_database():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS startups ("
                "startup_name TEXT, industry TEXT, funding_rounds INTEGER, "
                "funding_amount_musd REAL, valuation_musd REAL, revenue_musd REAL, "
                "employees INTEGER, market_share_pct REAL, profitable INTEGER, "
                "year_founded INTEGER, region TEXT, exit_status TEXT)"
            )
            yield connection
    finally:
        connection.close()


def records(data):
    return data.astype(object).where(pd.notna(data), None).to_dict(orient="records")


@app.get("/health", response_model=HealthResponse)
def health_check():
    return {"status": "ok", "version": "1.0.0"}


@app.post("/startups/upload", response_model=StartupUploadResponse)
async def upload_startups(file: UploadFile = File(...)):
    if Path(file.filename or "").suffix.lower() != ".csv":
        raise HTTPException(status_code=400, detail="Only CSV files are supported.")
    try:
        data = pd.read_csv(io.BytesIO(await file.read()))
        cleaned = prepare_startups(data)
        if cleaned.empty:
            raise ValueError("CSV must contain at least one valid startup.")
    except (ValueError, pd.errors.ParserError, UnicodeDecodeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    rows = cleaned.astype(object).where(pd.notna(cleaned), None)
    placeholders = ", ".join(["?"] * len(COLUMNS))
    with open_database() as connection:
        connection.execute("DELETE FROM startups")
        connection.executemany(
            f"INSERT INTO startups ({', '.join(COLUMNS)}) VALUES ({placeholders})",
            list(rows.itertuples(index=False, name=None)),
        )
    _trends_cache.clear()
    return {"filename": file.filename, "rows_before": len(data), "rows_after": len(cleaned)}


@app.get("/startups", response_model=StartupListResponse)
def get_startups(industry: Optional[str] = None, limit: int = Query(default=100, ge=1, le=5000)):
    with open_database() as connection:
        if industry is None:
            total = connection.execute("SELECT COUNT(*) FROM startups").fetchone()[0]
            rows = connection.execute("SELECT * FROM startups ORDER BY rowid LIMIT ?", (limit,)).fetchall()
        else:
            total = connection.execute(
                "SELECT COUNT(*) FROM startups WHERE industry = ? COLLATE NOCASE", (industry,)
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT * FROM startups WHERE industry = ? COLLATE NOCASE ORDER BY rowid LIMIT ?",
                (industry, limit),
            ).fetchall()
    return {"data": [dict(row) for row in rows], "total_rows": total}


@app.get("/industries", response_model=IndustryListResponse)
def get_industries():
    with open_database() as connection:
        data = pd.read_sql_query("SELECT * FROM startups", connection)
    if data.empty:
        return {"data": []}
    return {"data": records(summarize_industries(data))}


#part of Adriana´s feature
@app.get("/outcomes/compare", response_model=OutcomeCompareResponse, response_model_exclude_none=True)
def compare_outcomes(dimension: str, industry: Optional[str] = None):
    """Compare outcome groups, optionally inside one industry.

    Args:
        dimension: ``"profitable"`` or ``"exit_status"``.
        industry: Industry name to keep. Omitted means every startup.

    Returns:
        dict: ``data`` is one record per group, and ``dimension`` echoes the split.
    """
    with open_database() as connection:
        if industry is None:
            data = pd.read_sql_query("SELECT * FROM startups", connection)
        else:
            data = pd.read_sql_query(
                "SELECT * FROM startups WHERE industry = ? COLLATE NOCASE",
                connection,
                params=(industry,),
            )
    try:
        result = summarize_outcomes(data, dimension)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"data": records(result), "dimension": dimension}


@app.get("/startups/efficiency", response_model=EfficiencyResponse)
def get_efficiency(
    limit: int = Query(default=10, ge=1, le=50),
    min_funding: float = Query(default=1.0, ge=0),
    industry: Optional[str] = None,
):
    """Rank startups by valuation divided by funding.

    Args:
        limit: How many startups to return, from the top of the ranking.
        min_funding: Smallest funding amount, in millions of USD, allowed into the ranking.
        industry: Industry name to keep. Omitted means every startup.

    Returns:
        dict: ``data`` is the ranked startups, and ``min_funding`` echoes the floor.
    """
    query = (
        "SELECT startup_name, industry, funding_amount_musd, valuation_musd, "
        "employees, profitable, exit_status, "
        "ROUND(valuation_musd / funding_amount_musd, 2) AS valuation_multiple "
        "FROM startups "
        "WHERE funding_amount_musd >= ? AND funding_amount_musd > 0 "
        "AND valuation_musd IS NOT NULL"
    )
    params = [min_funding]
    if industry is not None:
        query += " AND industry = ? COLLATE NOCASE"
        params.append(industry)
    query += " ORDER BY valuation_musd / funding_amount_musd DESC LIMIT ?"
    params.append(limit)
    with open_database() as connection:
        rows = connection.execute(query, params).fetchall()
    return {"data": [dict(row) for row in rows], "min_funding": min_funding}
  
@app.get("/funding/trends")
def funding_trends(industry: str | None = None, region: str | None = None):
    """Total funding and startup count per founding year, optionally filtered.

    Results are cached per (industry, region) with a time-to-live (TTL).
    """
    key = (industry, region)
    now = time.time()
    cached = _trends_cache.get(key)
    if cached is not None and now - cached[0] < TRENDS_TTL_SECONDS:
        return {"cached": True, "data": cached[1]}

    with open_database() as connection:
        data = pd.read_sql_query("SELECT * FROM startups", connection)
    if data.empty:
        return {"cached": False, "data": []}
    if industry:
        data = data[data["industry"].str.lower() == industry.lower()]
    if region:
        data = data[data["region"].str.lower() == region.lower()]

    result = records(summarize_funding_by_year(data))
    _trends_cache[key] = (now, result)
    return {"cached": False, "data": result}

  
@app.get("/startups/options")
def startup_options():
    """Distinct industry and region values, so the UI adapts to the dataset."""
    with open_database() as connection:
        data = pd.read_sql_query("SELECT DISTINCT industry, region FROM startups", connection)
    industries = sorted(value for value in data["industry"].dropna().unique())
    regions = sorted(value for value in data["region"].dropna().unique())
    return {"industries": industries, "regions": regions}

  
@app.get("/correlation")
def get_correlation(
    columns: list[str] = Query(default = NUMERIC_COLUMNS),
    industry: str = "All",
    region: str = "All"
):
    with open_database() as connection:
        df = pd.read_sql_query("SELECT * FROM startups", connection)

    df = filter_companies(df, industry, region)

    try:
        if any(column not in NUMERIC_COLUMNS for column in columns):
            raise ValueError("Invalid variable selected.")

        if len(set(columns)) != len(columns):
            raise ValueError("Select distinct variables.")

        correlation = calculate_correlation(df, columns)

    except ValueError as error:
        raise HTTPException(status_code = 400, detail = str(error))

    return {
        "columns": columns,
        "company_count": len(df),
        "correlation": records(correlation),
        "data": records(df)
    }

  
@app.get("/clustering")
def get_clustering(
    columns: list[str] = Query(default = NUMERIC_COLUMNS),
    industry: str = "All",
    region: str = "All",
    k: int = 4
):
    with open_database() as connection:
        df = pd.read_sql_query("SELECT * FROM startups", connection)

    df = filter_companies(df, industry, region)

    try:
        if any(column not in NUMERIC_COLUMNS for column in columns):
            raise ValueError("Invalid variable selected.")

        if len(set(columns)) != len(columns):
            raise ValueError("Select distinct variables.")

        clustered_df, score = perform_clustering(df, columns, k)

    except ValueError as error:
        raise HTTPException(status_code = 400, detail = str(error))

    summary = clustered_df.groupby("Cluster")[columns].mean().reset_index()

    return {
        "columns": columns,
        "company_count": len(clustered_df),
        "k": k,
        "silhouette_score": score,
        "summary": records(summary),
        "data": records(clustered_df)
    }

