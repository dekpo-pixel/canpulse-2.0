# pipeline.py: the Extract and Transform steps, plus one function that runs the full ETL
import requests
from datetime import datetime

# Borrow the database functions from db.py
from db import get_connection, create_table, insert_rates

# The Bank of Canada API address for USD/CAD rates (from their docs)
BASE_URL = "https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json"


# Checks whether the input is a valid date in YYYY-MM-DD format
# Returns a specific error message, or None if the date is valid
def validate_date(date_string):
    try:
        # Try to turn the text into a real date
        input_date = datetime.strptime(date_string, "%Y-%m-%d")
    except ValueError:
        # Wrong format, or an impossible date like month 13
        return "Invalid format. Please use YYYY-MM-DD, e.g. 2025-08-25"

    # Reject dates in the future, since there are no rates for them yet
    if input_date > datetime.now():
        return "Use a current date"

    # No problems found
    return None


# EXTRACT: fetch USD/CAD rates from the Bank of Canada API
# New in 2.0: a timeout, a status-code check and clear error messages
def fetch_data(start_date):
    url = f"{BASE_URL}?start_date={start_date}"

    try:
        # Give up if the Bank of Canada hasn't answered within 10 seconds
        response = requests.get(url, timeout=10)
        # Raise an error if the status code is an error (4xx or 5xx)
        response.raise_for_status()
    except requests.exceptions.Timeout:
        raise RuntimeError("The Bank of Canada took too long to respond. Try again later.")
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Couldn't connect to the Bank of Canada. Check your internet connection.")
    except requests.exceptions.HTTPError:
        raise RuntimeError(f"The Bank of Canada returned an error (status {response.status_code}).")

    # Turn the JSON text into a Python dictionary
    return response.json()


# What the raw data from the Bank of Canada looks like:
# raw_data = {
#     "terms": {...},          # ignored
#     "seriesDetail": {...},   # ignored
#     "observations": [
#         {"d": "2025-08-25", "FXUSDCAD": {"v": "1.3835"}},
#         {"d": "2025-08-26", "FXUSDCAD": {"v": "1.3837"}},
#         {"d": "2025-08-27", "FXUSDCAD": {}},              # a bad day: no "v"
#         ...many more entries like this
#     ]
# }
#
# What we turn it into:
# [
#     {"date": "2025-08-25", "rate": 1.3835},
#     {"date": "2025-08-26", "rate": 1.3837}
# ]                                                         # the bad day is skipped

# TRANSFORM: flatten the nested API response into [{"date": ..., "rate": ...}]
def clean_data(raw_data):
    cleaned = []

    # Grab the list under "observations"
    # .get() returns an empty list [] instead of crashing if "observations" is missing
    for entry in raw_data.get("observations", []):
        # entry looks like: {"d": "2025-08-25", "FXUSDCAD": {"v": "1.3835"}}

        # Step 1: entry.get("FXUSDCAD", {})  -> {"v": "1.3835"}  
        # Step 2: .get("v")                  -> "1.3835" or none if missing
        value = entry.get("FXUSDCAD", {}).get("v")

        # A bad day like {"d": "2025-08-27", "FXUSDCAD": {}} gives value = None
        # continue = skip this day and move on to the next one
        if value is None:
            continue

        # Turn the text "1.3835" into the number 1.3835 and add the clean row
        cleaned.append({"date": entry["d"], "rate": float(value)})

    return cleaned

# The full ETL in one call: extract, transform, load into SQLite
# Returns (new days saved, total days fetched)
def run_pipeline(start_date):
    conn = get_connection()     # open the database
    create_table(conn)          # make sure the table exists

    raw = fetch_data(start_date)          # E: extract
    cleaned = clean_data(raw)             # T: transform
    added = insert_rates(conn, cleaned)   # L: load

    conn.close()                # close the database
    return added, len(cleaned)