# Import the requests library to make calls to web APIs and the csv library to write data to a CSV file
import requests
import csv
from datetime import datetime #import datetime to get the current date and time for the start_date parameter in the API call

# Checks whether the user's input is a valid date in YYYY-MM-DD format
# Checks the date and returns a specific error message, or None if it's valid
def validate_date(date_string):
    try:
        # Try to convert the string into an actual date object
        input_date = datetime.strptime(date_string, "%Y-%m-%d")
    except ValueError:
        # Format was wrong — this is the first specific error case
        return "Invalid format"
    
    # Check separately if it's a future date — the second specific error case
    if input_date > datetime.now():
        return "Use a current date"
    
    # No problems found — return None to mean "this date is valid"
    return None
    
# This function fetches the USD/CAD exchange rate data from the Bank of Canada's API
def fetch_data(start_date):
    # Build the URL using the user-provided start date
    url = f"https://www.bankofcanada.ca/valet/observations/FXUSDCAD/json?start_date={start_date}"
    #implemented start date to get data over a period of time.
   
    # Send a GET request to that URL (basically asking the API for data)
    # The result doesn't come back as the raw data yet but as a "response" object
    response = requests.get(url)
    
    # .json() converts the response into a Python dictionary/list
    # now it can be worked with like normal Python data
    data = response.json()
    
    # Send the data back to the user that called this function
    return data 

# what the raw data looks like:
#raw_data_example ={
#    "terms": {...},        # ignored data
 #   "seriesDetail": {...}, # ignored data
  #  "observations": [
   #     {"d": "2025-08-25", "FXUSDCAD": {"v": "1.3835"}},
    #    {"d": "2025-08-26", "FXUSDCAD": {"v": "1.3837"}},
     #   {"d": "2025-08-27", "FXUSDCAD": {"v": "1.3821"}},
        #many more entries like this
    #]
#}

# Takes the raw API response and extracts just the useful, cleaned data
def clean_data(raw_data):
    cleaned = []
    
    # Grab just the list of daily observations from the raw data
    observations = raw_data["observations"]
    
    # Go through each day's record one at a time
    for entry in observations:
        # Get the date (already a clean string, no changes needed)
        date = entry["d"]
        
        # Get the exchange rate value and convert it from a string to a float so math can be done.
        rate = float(entry["FXUSDCAD"]["v"])
        
        # Add this cleaned date+rate pair to our results list
        cleaned.append({"date": date, "rate": rate})
    
    return cleaned


# Takes the cleaned data and writes it to a CSV file
def save_data(cleaned_data, filename="exchange_rates.csv"):
    # newline="" prevents extra blank lines from appearing on Windows
    with open(filename, "w", newline="") as file:
        # DictWriter to write dictionaries directly as CSV rows
        writer = csv.DictWriter(file, fieldnames=["date", "rate"])
        
        # Write the header row (column titles) first
        writer.writeheader()
        
        # Write one row for every entry in our cleaned data
        writer.writerows(cleaned_data) 