#!/usr/bin/env python3
"""
Inspect all tables in the SQLite database to get exact names.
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

    # Get list of tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print("Tables in database:")
    for (tbl,) in tables:
        print(f" - '{tbl}'")  # show with quotes to see any spaces or special chars

    conn.close()


if __name__ == "__main__":
    main()
