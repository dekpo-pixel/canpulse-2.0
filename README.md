# CanPulse 2.0 🇨🇦

**CanPulse 2.0** is a data pipeline, REST API and dashboard for **USD → CAD exchange rates**. It pulls daily rates from the **Bank of Canada's Valet API**, combines them with the Bank's **legacy rates back to 2007**, stores **about 20 years of history** in a **SQLite** database, and analyzes it with **SQL**: yearly trends, all-time extremes, the biggest one-day moves, rolling averages and more.

It's a rebuild of my first project, [CanPulse](https://github.com/dekpo-pixel/canpulse). v1 fetched data from the Bank of Canada on every request and threw it away. 2.0 separates **collecting** the data from **serving** it, with a real database in between.

![CanPulse 2.0 dashboard](dashboard.png)

---

## What it does

- **Extract:** fetches daily USD/CAD rates from the Bank of Canada Valet API, plus the Bank's legacy noon rates for 2007 to 2016
- **Combine:** merges the two sources into one table, labelling every row with its `source`
- **Transform:** cleans the nested JSON into `date` + `rate` rows and skips days with missing values instead of crashing
- **Load:** saves the rows into SQLite with `INSERT OR IGNORE` on a primary key, so the pipeline is **idempotent**: re-running it never creates duplicates
- **Serve:** a FastAPI REST API that reads from the database, with SQL-powered analytics endpoints
- **Explore:** an interactive dashboard with date pickers, charts and an Insights tab for each SQL metric

---

## What's new in 2.0

| | v1 | 2.0 |
|---|---|---|
| Storage | Overwritten CSV file | **SQLite database** that builds up history |
| History | From a chosen date (2017 onward) | **About 20 years** (2007 onward) from **two combined data sources** |
| Each request | Calls the Bank of Canada every time | **Reads from the database** (faster, works if their site is down) |
| Duplicates | n/a | **Blocked** by a primary key + `INSERT OR IGNORE` |
| API failures | Could hang or crash | **Timeouts, status checks and clear error messages** |
| Bad data | One missing value crashed the pipeline | **Skipped safely** |
| Endpoints | `/`, `/rates` | **11 endpoints**, including 7 SQL analytics endpoints |
| Website | Typed dates, one table | **Date pickers, charts, key numbers, Insights tabs, Update button** |
| Security | n/a | **Parameterized queries** (no SQL injection), input validation and limits |

---

## Data sources

| Source | Period | What it is | `source` label |
|---|---|---|---|
| [Valet `FXUSDCAD`](https://www.bankofcanada.ca/rates/exchange/daily-exchange-rates/) | 2017 → today | The Bank of Canada's current daily average rate, updated every business day | `valet` |
| [Legacy noon rates](https://www.bankofcanada.ca/rates/exchange/legacy-noon-and-closing-rates/) | 2007 → 2016 | The Bank's older "noon rate", calculated with its previous method. No longer updated after April 2017 | `legacy` |

The two sources overlap in early 2017. Because they were calculated differently, the pipeline only keeps legacy days **before 2017**, so the current method is always used where both exist. Every row records its `source`, so the two can always be told apart, e.g. `SELECT source, COUNT(*) FROM rates GROUP BY source;`

Rates are only published on business days, so there are about 250 rows per year (no weekends or holidays).

---

## SQL analysis

Every metric is a SQL query in [`analysis.sql`](analysis.sql) (with comments on what it does and where it's useful in the real world), and the same queries power the API.

| # | Metric | SQL used |
|---|---|---|
| 1 | Yearly summary: average, low, high and swing | `GROUP BY`, aggregates |
| 2 | Monthly averages for a chosen year | `WHERE`, `GROUP BY`, parameterized `?` |
| 3 | All-time strongest and weakest CAD | subqueries, `UNION ALL` |
| 4 | Biggest one-day moves | window function `LAG()`, CTE |
| 5 | Year-over-year change | `FIRST_VALUE` / `LAST_VALUE`, `PARTITION BY` |
| 6 | 30-day rolling average | window frame `ROWS BETWEEN 29 PRECEDING AND CURRENT ROW` |
| 7 | Day-of-week pattern | `strftime`, `CASE` |

---

## API endpoints

Interactive docs are generated automatically at `/docs`.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | The dashboard |
| GET | `/summary` | Days stored, first and latest date, latest rate |
| GET | `/rates?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` | Rates for a date range (`end_date` optional) |
| POST | `/refresh?start_date=YYYY-MM-DD` | Fetch new rates from the Bank of Canada and save them |
| GET | `/stats/yearly` | Yearly summary |
| GET | `/stats/monthly?year=2020` | Monthly averages for one year |
| GET | `/stats/extremes` | Strongest and weakest CAD on record |
| GET | `/stats/biggest-moves?limit=10` | Largest one-day moves |
| GET | `/stats/yearly-change` | First vs last rate of each year, as a % |
| GET | `/stats/rolling-average?limit=30` | 30-day rolling average |
| GET | `/stats/weekday` | Average rate by weekday |

Errors use proper HTTP status codes: **400** for bad input, **404** when no data is stored for a request, and **502** when the Bank of Canada can't be reached.

---

## Project structure

```
canpulse-2.0/
├── pipeline.py     # Extract + Transform, and run_pipeline() for the full ETL
├── db.py           # Everything that talks to SQLite: schema, loading, queries
├── main.py         # Run the pipeline from the command line
├── api.py          # FastAPI REST API
├── index.html      # Dashboard (Tailwind CSS + Chart.js)
├── analysis.sql    # SQL analysis queries with explanations
└── requirements.txt
```

The database file (`canpulse.db`) is created by the pipeline and isn't stored in Git.

---

## Getting started

**Requirements:** Python 3.10+ and Git

```bash
git clone https://github.com/dekpo-pixel/canpulse-2.0.git
cd canpulse-2.0
pip install -r requirements.txt
```

**1. Load the data.** Run the pipeline twice, once for each source:
```bash
python main.py
```
- Choose **1** and enter `2017-01-01` to load the current rates (2017 onward)
- Run it again, choose **2** to load the legacy rates (2007 to 2016)

**2. Start the API and dashboard:**
```bash
uvicorn api:app --reload
```
Then open http://127.0.0.1:8000/ for the dashboard, or http://127.0.0.1:8000/docs for the API docs.

Run `python main.py` (option 1) again any time, or click **Update data** on the dashboard: only new days are added.

---

## Tech used

`Python` · `SQL` · `SQLite` · `FastAPI` · `Uvicorn` · `Requests` · `JavaScript` · `Tailwind CSS` · `Chart.js` · `Git`

---

## What I learned

Building 2.0 taught me how real data pipelines are structured: separating extraction from serving, designing a schema that prevents duplicates, writing idempotent loads, protecting queries with parameters, and handling failures from an external API without crashing. Adding the legacy data taught me how to combine two sources that were calculated differently, and how to decide which one wins where they overlap. I also went from basic SQL to window functions and CTEs, and learned how to turn SQL analysis into API endpoints and a dashboard.

**Next:** GridPulse, a pipeline and analysis of Alberta's hourly electricity prices.

---

Data: [Bank of Canada Valet API](https://www.bankofcanada.ca/valet/docs) · Built by David Ekpo