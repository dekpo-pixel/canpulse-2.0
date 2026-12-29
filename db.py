# db.py: everything that talks to the SQLite database lives here.
import sqlite3

# The database is a single file that lives next to the code
DB_PATH = "canpulse.db"


# Opens a connection to the database file (and creates the file if it doesn't exist yet)
def get_connection(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)

    # Lets us read rows like dictionaries: row["date"] instead of row[0]
    conn.row_factory = sqlite3.Row

    return conn


# Creates the rates table, but only if it isn't there already
def create_table(conn):
    # date is the PRIMARY KEY, so the same day can never be stored twice
    # source records where the row came from ('valet' = the Bank of Canada API)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS rates (
            date   TEXT PRIMARY KEY,
            rate   REAL NOT NULL,
            source TEXT NOT NULL DEFAULT 'valet'
        )
    """)

    # commit() actually saves the change to the file
    conn.commit()
# Saves cleaned rates into the database and returns how many were NEW
# rows looks like: [{"date": "2025-08-25", "rate": 1.3835}, ...]
def insert_rates(conn, rows, source="valet"):
    # Remember the total number of changes before we insert anything
    before = conn.total_changes

    # INSERT OR IGNORE skips any date that's already in the table (no duplicates)
    # The ? marks are placeholders: the real values are passed in separately,
    # which keeps the SQL safe from SQL injection" input is ran as sql code eg -- hackers use
    conn.executemany(
        "INSERT OR IGNORE INTO rates (date, rate, source) VALUES (?, ?, ?)",
        [(row["date"], row["rate"], source) for row in rows],
    )

    # Save the changes to the file
    conn.commit()

    # After minus before = how many rows were actually added
    return conn.total_changes - before

# Helper: run a SELECT and return the results as a list of normal dictionaries
# (normal dictionaries are easy to print, and FastAPI turns them straight into JSON)
def _fetch(conn, sql, params=()):
    cursor = conn.execute(sql, params)
    return [dict(row) for row in cursor.fetchall()]


# ---------------------------------------------------------------------------
# READING DATA
# ---------------------------------------------------------------------------

# Rates between two dates (end_date is optional), oldest first
def get_rates(conn, start_date, end_date=None):
    if end_date:
        return _fetch(conn, """
            SELECT date, rate
            FROM rates
            WHERE date BETWEEN ? AND ?
            ORDER BY date
        """, (start_date, end_date))

    return _fetch(conn, """
        SELECT date, rate
        FROM rates
        WHERE date >= ?
        ORDER BY date
    """, (start_date,))


# Overview of what's stored: number of days, first and latest date, and the latest rate
# (powers the headline numbers at the top of the website)
def get_summary(conn):
    row = conn.execute("""
        SELECT COUNT(*)  AS days,
               MIN(date) AS first_date,
               MAX(date) AS latest_date
        FROM rates
    """).fetchone()
    summary = dict(row)

    # The rate on the most recent day (None if the table is empty)
    latest = conn.execute(
        "SELECT rate FROM rates ORDER BY date DESC LIMIT 1"
    ).fetchone()
    summary["latest_rate"] = latest["rate"] if latest else None

    return summary


# ---------------------------------------------------------------------------
# METRICS (the same queries as analysis.sql, numbered the same way)
# rate = CAD needed to buy 1 USD, so a HIGHER rate means a WEAKER Canadian dollar
# ---------------------------------------------------------------------------

# 1. Yearly summary: average, lowest, highest, swing and number of days per year
def get_yearly_summary(conn):
    return _fetch(conn, """
        SELECT substr(date, 1, 4)              AS year,
               ROUND(AVG(rate), 4)             AS avg_rate,
               MIN(rate)                       AS low,
               MAX(rate)                       AS high,
               ROUND(MAX(rate) - MIN(rate), 4) AS swing,
               COUNT(*)                        AS trading_days
        FROM rates
        GROUP BY year
        ORDER BY year
    """)


# 2. Monthly averages for one year (the year is chosen by the user, so it uses ?)
def get_monthly_averages(conn, year):
    return _fetch(conn, """
        SELECT substr(date, 1, 7)  AS month,
               ROUND(AVG(rate), 4) AS avg_rate,
               MIN(rate)           AS low,
               MAX(rate)           AS high
        FROM rates
        WHERE substr(date, 1, 4) = ?
        GROUP BY month
        ORDER BY month
    """, (str(year),))


# 3. All-time extremes: the single day the CAD was weakest and the day it was strongest
def get_extremes(conn):
    return _fetch(conn, """
        SELECT 'CAD weakest' AS label, date, rate
        FROM (SELECT date, rate FROM rates ORDER BY rate DESC LIMIT 1)
        UNION ALL
        SELECT 'CAD strongest' AS label, date, rate
        FROM (SELECT date, rate FROM rates ORDER BY rate ASC LIMIT 1)
    """)


# 4. Biggest one-day moves: LAG() compares each day with the day before it
def get_biggest_moves(conn, limit=10):
    return _fetch(conn, """
        WITH daily AS (
            SELECT date,
                   rate,
                   LAG(rate) OVER (ORDER BY date) AS prev_rate
            FROM rates
        )
        SELECT date,
               prev_rate,
               rate,
               ROUND(rate - prev_rate, 4)                       AS change,
               ROUND(100.0 * (rate - prev_rate) / prev_rate, 2) AS pct_change
        FROM daily
        WHERE prev_rate IS NOT NULL
        ORDER BY ABS(rate - prev_rate) DESC
        LIMIT ?
    """, (limit,))


# 5. Year-over-year change: first vs last rate of each year, as a % change
#    (positive % = the CAD got weaker during that year)
def get_yearly_change(conn):
    return _fetch(conn, """
        WITH yearly AS (
            SELECT substr(date, 1, 4) AS year,
                   FIRST_VALUE(rate) OVER (PARTITION BY substr(date, 1, 4) ORDER BY date
                       ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS first_rate,
                   LAST_VALUE(rate)  OVER (PARTITION BY substr(date, 1, 4) ORDER BY date
                       ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_rate
            FROM rates
        )
        SELECT DISTINCT year,
               first_rate,
               last_rate,
               ROUND(100.0 * (last_rate - first_rate) / first_rate, 2) AS pct_change
        FROM yearly
        ORDER BY year
    """)


# 6. 30-day rolling average for the most recent days (newest first)
#    Each value is the average of that day and the 29 trading days before it
def get_rolling_average(conn, limit=30):
    return _fetch(conn, """
        SELECT date,
               rate,
               ROUND(AVG(rate) OVER (ORDER BY date
                   ROWS BETWEEN 29 PRECEDING AND CURRENT ROW), 4) AS rolling_30d_avg
        FROM rates
        ORDER BY date DESC
        LIMIT ?
    """, (limit,))


# 7. Day-of-week pattern: the average rate for each weekday
#    strftime('%w') gives 1 = Monday ... 5 = Friday (there are no weekend rates)
def get_weekday_pattern(conn):
    return _fetch(conn, """
        SELECT CASE strftime('%w', date)
                   WHEN '1' THEN 'Monday'
                   WHEN '2' THEN 'Tuesday'
                   WHEN '3' THEN 'Wednesday'
                   WHEN '4' THEN 'Thursday'
                   WHEN '5' THEN 'Friday'
               END                 AS weekday,
               ROUND(AVG(rate), 4) AS avg_rate,
               COUNT(*)            AS days
        FROM rates
        GROUP BY strftime('%w', date)
        ORDER BY strftime('%w', date)
    """)