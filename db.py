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