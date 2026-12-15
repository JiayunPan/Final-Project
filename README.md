# Startup Funding Dashboard

An interactive dashboard for exploring startup funding, comparing companies and industries, and identifying financial relationships and market trends to support investment research.

## Overview

The project follows a simple data pipeline:

**CSV dataset → SQLite database → FastAPI → Streamlit**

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

## Features

| Member | Feature | What a user can do |
|--------|---------|--------------------|
| Winnie | Relationship and peer group analysis | Explore correlations between startup characteristics and identify similar companies using K-means clustering. |
| Olga Almazova | Industry / sector analysis | Identify top industry verticals by comparing investment activity across sectors |
| Jiayun Pan | Funding trends by founding year | View total funding and number of startups per founding year, with an industry / region filter (cached endpoint) |
| Adriana Tarazona Villaverde | Outcome analysis | Compare startups by profitability and exit status and explore capital efficiency. |

### Feature Pull Requests

- Winnie Gao: [#10](https://github.com/JiayunPan/Final-Project/pull/10)
- Olga Almazova: [#9](https://github.com/JiayunPan/Final-Project/pull/9)
- Jiayun Pan: [#8](https://github.com/JiayunPan/Final-Project/pull/8)
- Adriana Tarazona Villaverde: [#11](https://github.com/JiayunPan/Final-Project/pull/11)

## Project Structure

```
Final-Project/
├── data/              # dataset CSV and the SQLite database (startups.db)
├── data_pipeline/     # data cleaning, validation, and analysis functions
├── src/               # shared helpers (response models, database, middleware)
├── app/               # Streamlit pages (dashboard.py is the entry point)
├── tests/             # tests — one per member's feature
├── team/              # each member's planned-feature notes
├── startup_api.py     # FastAPI backend (all endpoints)
├── requirements.txt
└── README.md
```

## Setup

```bash
git clone https://github.com/JiayunPan/Final-Project.git
cd Final-Project

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

## Data & Database

The app stores data in a SQLite database at `data/startups.db`. To create and
populate it, start the API (below), open `http://127.0.0.1:8000/docs`, and use
**POST `/startups/upload`** to upload `data/startup_data.csv`. The upload
cleans the data and writes it to the database.

## Running the App

Run the API and the dashboard in two separate terminals:

```bash
# Terminal 1 — start the API (FastAPI)
uvicorn startup_api:app --reload

# Terminal 2 — start the dashboard (Streamlit)
streamlit run app/dashboard.py
```

The dashboard opens at `http://localhost:8501`, with a sidebar linking the home
page and each member's feature. (Upload the CSV once, as described in
*Data & Database*, so the pages have data.)

## Tests

Run the full test suite from the project root:

```bash
python -m pytest
```

## Team

- Winnie Gao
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

## Homepage and Navigation 

The homepage provides dataset overview metrics and a searchable startup directory. Sidebar navigation connects all four analytical features into one Streamlit application.

- `app/home.py` — Homepage and company search.
- `app/dashboard.py` — Shared navigation and application entry point.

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

### Tests

`tests/test_outcome_dashboard.py` covers outcome group comparisons, industry filtering, capital efficiency rankings, empty and single
outcome results, API connection errors, and integration with the
uploaded dataset.

Pull request: [#11](https://github.com/JiayunPan/Final-Project/pull/11)

## Industry Funding Dashboard (Olga Almazova)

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

### Tests

`tests/test_industry_dashboard.py` covers industry rankings, missing funding values, empty and single industry results,
API connection errors, and integration with the uploaded dataset.

Pull request: [#9](https://github.com/JiayunPan/Final-Project/pull/9)

## Relationship and Peer Group Analysis (Winnie Gao)

This feature allows investors to explore relationships between startup characteristics and identify companies with similar profiles.

- Industry and region filters.
- Pearson correlation heatmap and interactive scatterplot.
- K-means clustering with customizable characteristics and slidebar for cluster counts.
- Standardization of variables before clustering.
- Silhouette score and summary table for interpreting peer groups.

The calculations are handled in `data_pipeline/correlation_clustering.py` through the `/correlation` and `/clustering` API endpoints. Results are displayed in `app/correlation_dashboard.py`.

Correlation does not imply causation, and clustering is used to explore company similarities rather than predict future performance.

### Tests

`tests/test_correlation_clustering.py` covers correlation accuracy, clustering, and invalid cluster counts. All three tests passed during individual feature testing.

Pull request: [#10](https://github.com/JiayunPan/Final-Project/pull/10)

## Funding Trends by Founding Year (Jiayun Pan)

This feature shows how startup funding changes over time — the total funding
and the number of startups per founding year — and lets a user filter by
industry and region to answer questions like which years AI startups raised
the most. Because the dataset has no funding date, the time axis is the
founding year (a vintage-year view).

The page does not read the database directly. It sends HTTP requests to the
API, and the API reads `data/startups.db`.

### Running the feature

Run the API and upload `data/startup_data.csv` once through
`POST /startups/upload` at `http://127.0.0.1:8000/docs`, then start the page:

```bash
uvicorn startup_api:app --reload
streamlit run app/funding_trends.py
```

The page opens at `http://localhost:8501`. The **Industry** and **Region**
dropdowns are filled from the dataset, so they adapt to new data. A line chart
shows total funding per founding year, a bar chart shows the number of startups
per year, and a table lists the totals, averages, and counts.

### API endpoints

Both routes are in `startup_api.py`.

`GET /funding/trends?industry=&region=`
Reads the `startups` table, applies the optional industry and region filters,
and calls `summarize_funding_by_year`. The response is `{cached, data}`, where
`data` is a list of `{year_founded, startup_count, funding_records,
total_funding_musd, average_funding_musd}` ordered by year.

`GET /startups/options`
Returns the distinct industries and regions in the dataset, used to fill the
filter dropdowns so they adapt to any dataset.

### Aggregation

`summarize_funding_by_year(data)` in `data_pipeline/startup_processing.py`
groups the startups by `year_founded` and returns, per year, the startup count,
the number of rows with funding data, the total funding, and the average
funding (in millions of USD).

### Caching

The `/funding/trends` endpoint caches each result under a key that includes the
request parameters — `(industry, region)` — so different filters are cached
separately, and a repeated request with the same filter reuses the cached
response instead of re-querying the database. Entries expire after a TTL, and
the cache is cleared whenever a new CSV is uploaded through
`POST /startups/upload`, so results update when the data changes. This is the
cache invalidation required for the Interactive Visualization track.

### Tests

`tests/test_funding_trends.py` has four tests: that the aggregation groups by
founding year correctly, that the endpoint returns data and an industry filter
lowers the counts, that the filter options come from the dataset, and that the
cache is cleared after a new upload. All four passed during individual feature
testing.

Pull request: [#8](https://github.com/JiayunPan/Final-Project/pull/8)
