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