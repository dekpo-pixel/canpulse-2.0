# Import FastAPI, plus HTTPException for sending proper error responses
from fastapi import FastAPI, HTTPException

# FileResponse lets us send back an actual file (the HTML page) instead of JSON
from fastapi.responses import FileResponse

# Import the existing pipeline functions
from pipeline import fetch_data, clean_data, validate_date

# Create the FastAPI application
app = FastAPI()

# This route handles the homepage ("/") — when visited, it serves the index.html file
@app.get("/")
def serve_homepage():
    return FileResponse("index.html")

# This connects the URL path "/rates" to the function below it
@app.get("/rates")
def get_rates(start_date: str):
    # Check the date and get back either an error message (string) or None (meaning it's valid)
    error = validate_date(start_date)

    # If there is an error message, reject the request and send it back to whoever asked
    if error:
        # status_code=400 means "Bad Request" — the user sent something invalid
        # detail carries our specific error message ("Invalid format" or "Future date not allowed")
        raise HTTPException(status_code=400, detail=error)

    #valid date so run pipeline normally.
    raw = fetch_data(start_date)
    cleaned = clean_data(raw)

    # Return the cleaned data 
    return cleaned