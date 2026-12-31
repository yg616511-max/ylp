#!/usr/bin/env python3
"""
View the contents of the 'config' table in the SQLite database.
"""

import sqlite3
import sys
from pathlib import Path

DB_PATH = Path("/root/YLPay/ghost-billing-lab/billing_ghost.db")


def main():
    if not DB_PATH.is_file():
        print(f"Database not found: {DB_PATH}", file=sys.stderr)
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Fetch all rows from config table
    cursor.execute("SELECT name, value FROM config")
    rows = cursor.fetchall()
    print("Config table contents:")
    for name, value in rows:
        print(f" - {name}: {value}")

    conn.close()


if __name__ == "__main__":
    main()
