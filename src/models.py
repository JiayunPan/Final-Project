"""Shapes of the JSON returned by the startup API."""

from typing import Optional

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    version: str


class StartupUploadResponse(BaseModel):
    filename: str
    rows_before: int
    rows_after: int


class Startup(BaseModel):
    startup_name: Optional[str] = None
    industry: Optional[str] = None
    funding_rounds: Optional[int] = None
    funding_amount_musd: Optional[float] = None
    valuation_musd: Optional[float] = None
    revenue_musd: Optional[float] = None
    employees: Optional[int] = None
    market_share_pct: Optional[float] = None
    profitable: Optional[int] = None
    year_founded: Optional[int] = None
    region: Optional[str] = None
    exit_status: Optional[str] = None


class StartupListResponse(BaseModel):
    data: list[Startup]
    total_rows: int


class IndustrySummary(BaseModel):
    industry: Optional[str] = None
    startup_count: int
    funding_records: int
    total_funding_musd: Optional[float] = None
    average_funding_musd: Optional[float] = None


class IndustryListResponse(BaseModel):
    data: list[IndustrySummary]


class OutcomeSummary(BaseModel):
    startup_count: int
    median_funding_musd: Optional[float] = None
    median_valuation_musd: Optional[float] = None
    median_valuation_multiple: Optional[float] = None
    median_revenue_multiple: Optional[float] = None
    median_employees: Optional[float] = None
    profitable: Optional[int] = None
    exit_status: Optional[str] = None


class OutcomeCompareResponse(BaseModel):
    data: list[OutcomeSummary]
    dimension: str


class EfficiencyRow(BaseModel):
    startup_name: Optional[str] = None
    industry: Optional[str] = None
    funding_amount_musd: Optional[float] = None
    valuation_musd: Optional[float] = None
    employees: Optional[int] = None
    profitable: Optional[int] = None
    exit_status: Optional[str] = None
    valuation_multiple: Optional[float] = None


class EfficiencyResponse(BaseModel):
    data: list[EfficiencyRow]
    min_funding: float
