# Final-Project — VC & Startup Funding Dashboard

An interactive dashboard for exploring startup venture-capital (VC) funding data.
Users can compare companies, industries, and funding patterns through a set of
API-driven visualizations.

## Overview

The project follows a simple data pipeline:

**CSV dataset → SQLite database → FastAPI endpoints → Streamlit dashboard**

Raw startup data is loaded into a shared SQLite database. A FastAPI backend
exposes endpoints that query the database, and the Streamlit front end calls
those endpoints to render interactive charts.

## Dataset

- Source: Kaggle — *Startup Growth and Funding Trends*
  (`samayashar/startup-growth-and-funding-trends`)
- 500 startups, with fields including Industry, Funding Amount (M USD),
  Valuation, Revenue, Employees, Market Share, Year Founded, Region, and
  Exit Status.
- Note: the dataset has **no funding-date column**, so time-based analysis
  uses `Year Founded` (vintage-year view).

## Tech Stack

- **Database:** SQLite
- **Backend / API:** FastAPI
- **Frontend / Visualization:** Streamlit
- **Language:** Python

## Features

| Member | Feature | What a user can do |
|--------|---------|--------------------|
| Winnie | Company comparison | Compare companies by growth, financial performance, and competitive positioning |
| Olga Almazova | Industry / sector analysis | Rank industries by total funding, average funding, or number of startups |
| Jiayun Pan | Funding trends by founding year | View total funding and number of startups per founding year, with an industry / region filter (cached endpoint) |
| Adriana Tarazona Villaverde | Outcome profiling and capital efficiency | Compare startups by exit status or profitability, see median funding, valuation, and value per dollar raised, and rank a top 10 by that ratio |

_PR links for each feature will be added here as they are merged._

## Project Structure (planned)

```
Final-Project/
├── data/        # raw dataset + SQLite database
├── api/         # FastAPI backend (endpoints)
├── app/         # Streamlit dashboard
├── tests/       # tests (one per member feature)
├── team/        # each member's planned-feature notes
├── requirements.txt
└── README.md
```

## Setup

```bash
git clone https://github.com/JiayunPan/Final-Project.git
cd Final-Project

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt  # (to be added)
```

## Data & Database

- Download the dataset from the Kaggle link above and place the CSV in `data/`.
- Initialize the SQLite database: _(initialization command to be added)_

## Running the App

```bash
# Start the API (FastAPI)
uvicorn api.main:app --reload        # (path to be confirmed)

# Start the dashboard (Streamlit)
streamlit run app/dashboard.py       # (path to be confirmed)
```

## Tests

```bash
pytest # (tests to be added)
```

## Team

- Winnie
- Olga Almazova
- Jiayun Pan
- Adriana Tarazona Villaverde

## Startup Processing API

Install the requirements above, then run `uvicorn startup_api:app --reload` and
open `http://127.0.0.1:8000/docs`. Use `POST /startups/upload` to upload
`data/startup_data.csv`, `GET /startups` to list or filter by industry, and
`GET /industries` to compare startup counts and total and average funding in
millions of USD. The data is saved in `data/startups.db`.

The pipeline checks the startup columns and numeric values, removes exact
duplicates and rows missing a startup name or industry, and preserves other
missing values. It does not automatically remove outliers, because large
funding amounts can be valid. Industry funding totals describe this dataset;
they do not measure investment returns or constitute investment advice.

## Outcome Profiling (Adriana Tarazona Villaverde)

This feature asks which startups turn funding into value. It splits the companies by an outcome, compares a typical company in each group, plots every company, and ranks the highest valuation-per-dollar-raised. The groups can look similar. That is a result, not something the page hides.

The page does not read the database. It sends HTTP requests to the API, and the API reads `data/startups.db`.

### What the page shows

`app/outcomes.py` is the Streamlit page. Run the API first, upload `data/startup_data.csv` once through `POST /startups/upload`, then start the page:

```bash
uvicorn startup_api:app --reload --port 8000
streamlit run app/outcomes.py
```

The page opens at `http://localhost:8501`. On startup it calls `GET /health` on ports 8000, 8001, and 8002 and fills the sidebar with the first one that answers. Set `STARTUP_API_URL` to skip that search.

Widgets:

- **API address** is a sidebar text box. Every later request goes to that address.
- **Split by** is a select box with `Exit status` or `Profitable`. Exit status groups companies into Private, Acquired, and IPO. Profitable groups them into not profitable (`0`) and profitable (`1`).
- **Industry** is a select box. `All industries` sends no industry filter. The other choices come from `GET /industries`.

Sections, from top to bottom:

- **Group Comparison** shows one card per group. Each card has the company count and the median funding, valuation, valuation multiple, revenue multiple, and employees. Cards other than the reference group also show the percent gap versus that reference. The reference is Private, or Not profitable. Those percents are computed in the page from the two medians.
- **Funding vs. Valuation** is a log-log scatter of every company in the current filter. Funding is the horizontal axis and valuation is the vertical axis. Color is the outcome selected in **Split by**.
- **Top 10 by Capital Efficiency** is a table ranked by valuation divided by funding. The page requests it with `limit=10` and `min_funding=1`, so a company that raised less than $1M stays out of this table.
- A limitations note at the bottom: valuation is an estimate, the ratio ignores how long the company took, medians do not describe the spread, and the gaps are associations rather than causes.

### Aggregation

`summarize_outcomes(data, dimension)` in `data_pipeline/startup_processing.py` does the group math. `dimension` must be `profitable` or `exit_status`. Any other value raises `ValueError`. Rows with `funding_amount_musd` of 0 or less are dropped before the division. Each remaining row gets `valuation_musd / funding_amount_musd` and `revenue_musd / funding_amount_musd`. The function groups by the chosen column and returns the count plus the median of funding, valuation, both multiples, and employees, rounded to two decimals.

### API endpoints

Both routes are in `startup_api.py`. Industry filters use `COLLATE NOCASE` and `?` placeholders. A bad `dimension` becomes HTTP 400.

`GET /outcomes/compare?dimension=&industry=`

Reads the `startups` table, keeps one industry when `industry` is present, and calls `summarize_outcomes`. The response model is `OutcomeCompareResponse`: `dimension`, plus `data`, a list of `OutcomeSummary`. Each summary has `startup_count`, `median_funding_musd`, `median_valuation_musd`, `median_valuation_multiple`, `median_revenue_multiple`, and `median_employees`. The group label is `exit_status` or `profitable`, and the unused one is left out.

`GET /startups/efficiency?limit=&min_funding=&industry=`

This route is SQL only. It keeps rows with funding at least `min_funding` and greater than 0, and with a non-null valuation. It orders by `valuation_musd / funding_amount_musd` descending. `limit` defaults to 10 and must be from 1 to 50. `min_funding` defaults to 1. The response model is `EfficiencyResponse`: `min_funding`, plus `data`, a list of `EfficiencyRow` with the company name, industry, funding, valuation, employees, profitable flag, exit status, and `valuation_multiple` rounded to two decimals.

The page also uses the existing `GET /health`, `GET /industries`, and `GET /startups` routes. `GET /startups` supplies the points for the scatter, with `limit=5000`.

### Response models

`src/models.py` holds the Pydantic models FastAPI uses as `response_model`. They describe the JSON and appear in the docs at `/docs`. The models for this feature are `OutcomeSummary`, `OutcomeCompareResponse`, `EfficiencyRow`, and `EfficiencyResponse`. The same file also describes the shared routes: `HealthResponse`, `StartupUploadResponse`, `Startup`, `StartupListResponse`, `IndustrySummary`, and `IndustryListResponse`.

### Libraries and other technical details

- **FastAPI** and **Uvicorn** serve the API. **Pydantic** validates the responses.
- **SQLite**, through the `sqlite3` standard library, stores the table in `data/startups.db`. `open_database()` creates the table if it is missing.
- **pandas** builds the group medians. The efficiency ranking stays in SQL.
- **Streamlit** renders the page. **httpx** performs its GET requests. **Altair**, installed with Streamlit, draws the log-log scatter. **pandas** turns the ranking JSON into the table.
- `src/middleware.py` logs each request and adds an `X-Request-ID` header. It is registered on the app with `app.middleware("http")(log_requests)`.
- The page theme is the dark theme in `.streamlit/config.toml`.
- `streamlit` and `httpx` are listed in `requirements.txt` with the existing FastAPI and pandas requirements.

## Industry funding dashboard

Run the API and upload `data/startup_data.csv` using `POST /startups/upload`
at `http://127.0.0.1:8000/docs`. Then run:

```bash
streamlit run app/industries.py
```

The page reads `GET /industries` from the API. Select a ranking measure and
the number of industries to compare. The chart and table show the same ranked
industries, including their startup counts and the number with funding data.
Missing funding is excluded from funding totals and averages. An industry with
no funding data is excluded when ranking by funding, but can still be ranked
by startup count. Use the sidebar or the `STARTUP_API_URL` environment variable
to point the page to a different API address.
