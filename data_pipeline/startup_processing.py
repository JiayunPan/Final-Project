"""Prepare startup records and summarize funding by industry."""

import pandas as pd
import logging


logger = logging.getLogger(__name__)

from .data_processor import remove_duplicates


STARTUP_COLUMNS = {
    "Startup Name": "startup_name",
    "Industry": "industry",
    "Funding Rounds": "funding_rounds",
    "Funding Amount (M USD)": "funding_amount_musd",
    "Valuation (M USD)": "valuation_musd",
    "Revenue (M USD)": "revenue_musd",
    "Employees": "employees",
    "Market Share (%)": "market_share_pct",
    "Profitable": "profitable",
    "Year Founded": "year_founded",
    "Region": "region",
    "Exit Status": "exit_status",
}
NUMERIC_COLUMNS = [
    "funding_rounds", "funding_amount_musd", "valuation_musd",
    "revenue_musd", "employees", "market_share_pct", "profitable",
    "year_founded",
]


def prepare_startups(data):
    """Normalize columns and validate records without dropping valid outliers."""
    missing = [column for column in STARTUP_COLUMNS if column not in data.columns]
    if missing:
        raise ValueError(f"Required columns are missing: {missing}")

    cleaned = data[list(STARTUP_COLUMNS)].rename(columns=STARTUP_COLUMNS).copy()
    for column in ["startup_name", "industry", "region", "exit_status"]:
        cleaned[column] = cleaned[column].astype("string").str.strip().replace("", pd.NA)
    for column in NUMERIC_COLUMNS:
        values = pd.to_numeric(cleaned[column], errors="coerce")
        if (cleaned[column].notna() & values.isna()).any():
            raise ValueError(f"Invalid numeric values in {column}")
        if values.isin([float("inf"), float("-inf")]).any():
            raise ValueError(f"Invalid numeric values in {column}")
        cleaned[column] = values

    cleaned = remove_duplicates(cleaned)
    cleaned = cleaned.dropna(subset=["startup_name", "industry"])
    if (cleaned[NUMERIC_COLUMNS].drop(columns="year_founded") < 0).any().any():
        raise ValueError("Startup counts and amounts cannot be negative")
    if not cleaned["profitable"].dropna().isin([0, 1]).all():
        raise ValueError("profitable must be 0 or 1")
    if (cleaned["market_share_pct"].dropna() > 100).any():
        raise ValueError("market_share_pct cannot exceed 100")
    return cleaned.reset_index(drop=True)


def summarize_industries(data):
    """Rank industries by reported total funding in millions of USD."""
    summary = data.groupby("industry", as_index=False).agg(
        startup_count=("startup_name", "size"),
        funding_records=("funding_amount_musd", "count"),
        total_funding_musd=("funding_amount_musd", lambda values: values.sum(min_count=1)),
        average_funding_musd=("funding_amount_musd", "mean"),
    )
    return summary.sort_values(
        ["total_funding_musd", "industry"], ascending=[False, True], na_position="last"
    ).reset_index(drop=True)


#part of Adriana´s feature
def summarize_outcomes(data, dimension):
    """Summarize funding efficiency for one outcome column.

    Args:
        data: Cleaned startup table, one row per company.
        dimension: ``"profitable"`` or ``"exit_status"``.

    Returns:
        DataFrame: One row per group, with the company count and the median
        funding, valuation, valuation multiple, revenue multiple, and employees.

    Raises:
        ValueError: If dimension is not ``"profitable"`` or ``"exit_status"``.
    """
    if dimension not in {"profitable", "exit_status"}:
        logger.error("Unsupported outcome dimension: %s", dimension)
        raise ValueError(f"Unsupported outcome dimension: {dimension}")

    # A funding amount of zero cannot be used as a divisor.
    comparable = data.loc[data["funding_amount_musd"] > 0].copy()
    comparable["valuation_multiple"] = (
        comparable["valuation_musd"] / comparable["funding_amount_musd"]
    )
    comparable["revenue_multiple"] = (
        comparable["revenue_musd"] / comparable["funding_amount_musd"]
    )

    summary = comparable.groupby(dimension).agg(
        startup_count=("startup_name", "size"),
        median_funding_musd=("funding_amount_musd", "median"),
        median_valuation_musd=("valuation_musd", "median"),
        median_valuation_multiple=("valuation_multiple", "median"),
        median_revenue_multiple=("revenue_multiple", "median"),
        median_employees=("employees", "median"),
    )
    return summary.reset_index().round(2) 
def summarize_funding_by_year(data):
    """Total funding and startup count per founding year (vintage view)."""
    summary = data.groupby("year_founded", as_index=False).agg(
        startup_count=("startup_name", "size"),
        funding_records=("funding_amount_musd", "count"),
        total_funding_musd=("funding_amount_musd", lambda values: values.sum(min_count=1)),
        average_funding_musd=("funding_amount_musd", "mean"),
    )
    return summary.sort_values("year_founded").reset_index(drop=True)
