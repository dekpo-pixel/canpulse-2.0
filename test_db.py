# test_db.py: check that inserting works and duplicates are skipped
from db import get_connection, create_table, insert_rates

conn = get_connection()
create_table(conn)

fake_rates = [
    {"date": "2025-08-25", "rate": 1.3835},
    {"date": "2025-08-26", "rate": 1.3837},
]

print("First insert, new rows:", insert_rates(conn, fake_rates))    # should be 2
print("Second insert, new rows:", insert_rates(conn, fake_rates))   # should be 0

conn.close()