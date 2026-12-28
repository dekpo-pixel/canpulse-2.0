# test_db.py: a quick check that the database and table get created
from db import get_connection, create_table

conn = get_connection()      # opens (or creates) canpulse.db
create_table(conn)           # builds the rates table if it isn't there
print("Table created!")
conn.close()                 # close connection to the database file