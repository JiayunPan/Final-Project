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
| Adriana Tarazona Villaverde | _TBD_ | _TBD_ |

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
