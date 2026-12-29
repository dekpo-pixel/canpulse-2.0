# main.py: run the pipeline from the command line
from pipeline import validate_date, run_pipeline


def main():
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