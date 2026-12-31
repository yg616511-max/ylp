#!/usr/bin/env python3
"""
Process the ghost billing SQLite database and print a simple summary.

Usage:
    python3 process_billing.py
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

    # List all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print("Tables in database:")
    for (tbl,) in tables:
        print(f" - {tbl}")
        # Count rows in each table
        cursor.execute(f'SELECT COUNT(*) FROM "{tbl}"')
        (cnt,) = cursor.fetchone()
        print(f"   {cnt} rows")
    conn.close()


if __name__ == "__main__":
    main()
