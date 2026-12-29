# api.py: the REST API. Every endpoint reads from canpulse.db instead of calling
# the Bank of Canada on every click (that was the big v1 weakness).

# FastAPI builds the API, HTTPException sends clear errors, Query adds rules to parameters
from fastapi import FastAPI, HTTPException, Query

# FileResponse lets us send back an actual file (the HTML page) instead of JSON
from fastapi.responses import FileResponse

# date checking + the full pipeline, and the database functions
from pipeline import validate_date, run_pipeline
import db #many functions in db.py will be used.

# Create the FastAPI application (the title shows on the auto-generated /docs page)
app = FastAPI(title="CanPulse 2.0", description="USD/CAD exchange rates from the Bank of Canada, stored in SQLite")


# Helper: open the database, run one db.py function, close the database, return the result
# This saves from repeating "open, create table, close" in every endpoint
def query_db(function, *args): #takes funcunction and arguments passed to the function
    conn = db.get_connection() #opens database connection
    db.create_table(conn)          # makes sure the table exists, even on a brand-new database
    result = function(conn, *args) #calls the function passed in with connection and any other arguments
    conn.close()
    return result


# Homepage: send the webpage
@app.get("/")
def serve_homepage():
    return FileResponse("index.html")


# Overview for the dashboard: days stored, first/latest date and the latest rate
@app.get("/summary")
def summary():
    return query_db(db.get_summary)


# Rates for a date range, read from the database
# Example: /rates?start_date=2025-01-01&end_date=2025-03-31  (end_date is optional)
@app.get("/rates")
def get_rates(start_date: str, end_date: str = None):
    # Check the start date (same validate_date as v1)
    error = validate_date(start_date)
    if error:
        raise HTTPException(status_code=400, detail=error)

    # If an end date was given, check it too, and make sure it isn't before the start
    if end_date:
        error = validate_date(end_date)
        if error:
            raise HTTPException(status_code=400, detail=f"End date: {error}")
        if end_date < start_date:
            raise HTTPException(status_code=400, detail="End date must be on or after the start date")

    rates = query_db(db.get_rates, start_date, end_date)

    # Nothing stored for that range yet: say so clearly (404 = not found)
    if not rates:
        raise HTTPException(
            status_code=404,
            detail="No rates stored for that range yet. Run the pipeline first (python main.py).",
        )

    return rates


# Fetch new data from the Bank of Canada and save it (POST = "create new data" in REST)
# Example: POST /refresh?start_date=2026-12-01
@app.post("/refresh")
def refresh(start_date: str):
    error = validate_date(start_date)
    if error:
        raise HTTPException(status_code=400, detail=error)

    try:
        added, fetched = run_pipeline(start_date)
    except RuntimeError as e:
        # The Bank of Canada failed; 502 = "the server we depend on had a problem"
        raise HTTPException(status_code=502, detail=str(e))

    return {"fetched": fetched, "added": added, "skipped": fetched - added}


# ---------------------------------------------------------------------------
# STATS: one endpoint per metric in db.py / analysis.sql
# ---------------------------------------------------------------------------

# 1. Average, low, high and swing for every year
@app.get("/stats/yearly")
def yearly_summary():
    return query_db(db.get_yearly_summary)


# 2. Monthly averages for one year. Example: /stats/monthly?year=2020
@app.get("/stats/monthly")
def monthly_averages(year: int = Query(..., ge=1950, le=2100)):
    data = query_db(db.get_monthly_averages, year)
    if not data:
        raise HTTPException(status_code=404, detail=f"No rates stored for {year}")
    return data


# 3. The single day the CAD was weakest and the day it was strongest
@app.get("/stats/extremes")
def extremes():
    return query_db(db.get_extremes)


# 4. The biggest one-day moves. Example: /stats/biggest-moves?limit=5
@app.get("/stats/biggest-moves")
def biggest_moves(limit: int = Query(10, ge=1, le=100)):
    return query_db(db.get_biggest_moves, limit)


# 5. First vs last rate of each year, as a % change
@app.get("/stats/yearly-change")
def yearly_change():
    return query_db(db.get_yearly_change)


# 6. 30-day rolling average for the most recent days. Example: /stats/rolling-average?limit=60
@app.get("/stats/rolling-average")
def rolling_average(limit: int = Query(30, ge=1, le=365)):
    return query_db(db.get_rolling_average, limit)


# 7. Average rate for each day of the week
@app.get("/stats/weekday")
def weekday_pattern():
    return query_db(db.get_weekday_pattern)