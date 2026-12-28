from pipeline import fetch_data, validate_date, clean_data, save_data

def main():
    start_date = input("Enter a start date (YYYY-MM-DD): ")
    
    # Keep looping while there's an error message returned
    error = validate_date(start_date)
    while error:
        print(error)  # Show the specific error message
        start_date = input("Enter a start date (YYYY-MM-DD): ")
        error = validate_date(start_date)

    raw = fetch_data(start_date)
    cleaned = clean_data(raw)
    save_data(cleaned)
    print("Pipeline complete! Data saved to exchange_rates.csv")

if __name__ == "__main__":
    main()