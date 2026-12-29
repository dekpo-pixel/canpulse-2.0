# pipeline.py: the Extract and Transform steps, plus one function that runs the full ETL
import requests
from datetime import datetime

# Borrow the database functions from db.py
from db import get_connection, create_table, insert_rates

# The Bank of Canada API address for USD/CAD rates (from their docs)
BASE_URL = "https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json"

# *** Legacy data: the Bank of Canada's old "noon rates" (2007 to April 2017), in one group
# *** They were calculated with an older method and are no longer updated
LEGACY_URL = "https://www.bankofcanada.ca/valet/observations/group/LEGACY_NOON_RATES/json"

# *** Only legacy days BEFORE this date are kept. From 2017 on we already have the
# *** current daily-average data, so the newer method always wins where they overlap
LEGACY_CUTOFF = "2017-01-01"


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


# *** Helper: GET any Bank of Canada URL and return the JSON as a Python dictionary
# *** (the error handling used to live inside fetch_data; it moved here so the
# *** current data AND the legacy data can both use it without repeating code)
def _get_json(url):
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


# EXTRACT: fetch USD/CAD rates from the Bank of Canada API
# New in 2.0: a timeout, a status-code check and clear error messages (in _get_json)
def fetch_data(start_date):
    url = f"{BASE_URL}?start_date={start_date}"
    return _get_json(url)     # *** now uses the shared helper above


# *** EXTRACT (legacy): fetch the old noon rates for every currency (2007 to 2017)
def fetch_legacy_data():
    return _get_json(LEGACY_URL)


# *** The legacy group holds MANY currencies, each with its own code.
# *** Look through "seriesDetail" (the list of codes and their names) to find the US dollar one.
# *** seriesDetail looks like: {"IEXE0101": {"label": "USD", "description": "U.S. dollar"}, ...}
def find_usd_series(raw_data):
    for code, details in raw_data.get("seriesDetail", {}).items():
        label = details.get("label", "")
        description = details.get("description", "")
        # The plain US dollar rate, not "U.S. dollar (high)", "(closing)" or similar
        plain_usd = description.lower().startswith("u.s. dollar") and "(" not in description
        if label == "USD" or plain_usd:
            return code
    raise RuntimeError("Couldn't find the U.S. dollar series in the legacy data.")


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
# *** series = which code to read the rate from. "FXUSDCAD" by default (the current data);
# *** the legacy data passes in its own US dollar code instead
def clean_data(raw_data, series="FXUSDCAD"):
    cleaned = []

    # Grab the list under "observations"
    # .get() returns an empty list [] instead of crashing if "observations" is missing
    for entry in raw_data.get("observations", []):
        # entry looks like: {"d": "2025-08-25", "FXUSDCAD": {"v": "1.3835"}}

        # Step 1: entry.get("FXUSDCAD", {})  -> {"v": "1.3835"}  
        # Step 2: .get("v")                  -> "1.3835" or none if missing
        value = entry.get(series, {}).get("v")     # *** "FXUSDCAD" replaced by series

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


# *** The full ETL for the LEGACY data: extract, transform, load into the same table
# *** Rows are labelled source = 'legacy' so they can always be told apart from 'valet' rows
# *** Returns (new days saved, total legacy days kept)
def run_legacy_pipeline():
    conn = get_connection()
    create_table(conn)

    raw = fetch_legacy_data()                          # E: extract
    series = find_usd_series(raw)                      # find the US dollar code
    cleaned = clean_data(raw, series)                  # T: transform

    # Keep only days before 2017, so the current data is used wherever they overlap
    cleaned = [row for row in cleaned if row["date"] < LEGACY_CUTOFF]

    added = insert_rates(conn, cleaned, source="legacy")   # L: load

    conn.close()
    return added, len(cleaned)