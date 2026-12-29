# main.py: run the pipeline from the command line
from pipeline import validate_date, run_pipeline, run_legacy_pipeline   # *** added run_legacy_pipeline


# *** Option 2: load the Bank of Canada's legacy rates (2007 to 2016)
def load_legacy():
    try:
        added, kept = run_legacy_pipeline()
    except RuntimeError as e:
        print(f"Legacy load failed: {e}")
        return

    print(f"Legacy load complete! Found {kept} days before 2017, saved {added} new days to canpulse.db")
    if added < kept:
        print(f"Skipped {kept - added} days that were already in the database")


def main():
    # *** A small menu so you can choose which data to load
    print("1. Fetch current rates from a start date (2017 onward)")
    print("2. Load legacy rates (2007 to 2016)")
    choice = input("Choose 1 or 2: ").strip()

    if choice == "2":
        load_legacy()
        return

    start_date = input("Enter a start date (YYYY-MM-DD): ")

    # Keep asking until the date is valid (same as v1)
    error = validate_date(start_date)
    while error:
        print(error)
        start_date = input("Enter a start date (YYYY-MM-DD): ")
        error = validate_date(start_date)

    try:
        # Run the whole ETL: fetch -> clean -> save into canpulse.db
        added, fetched = run_pipeline(start_date)
    except RuntimeError as e:
        # If the API call failed, show the clear message from fetch_data instead of crashing
        print(f"Pipeline failed: {e}")
        return

    print(f"Pipeline complete! Fetched {fetched} days, saved {added} new days to canpulse.db")

    # If some days were already saved, say how many were skipped
    if added < fetched:
        print(f"Skipped {fetched - added} days that were already in the database")


if __name__ == "__main__":
    main()