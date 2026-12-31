#!/usr/bin/env python3
"""
Inspect the schema of the config table in the SQLite database.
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
        print(f" - {tbl}")

    # Get schema for config table (use proper quoting)
    config_table = tables[2]  # config is the third table
    cursor.execute(f"PRAGMA table_info({config_table})")
    config_schema = cursor.fetchall()
    print("\nConfig table schema:")
    for col in config_schema:
        print(f" - {col[0]} ({col[1]}, {col[2]}, {col[3]}, {col[4]}, {col[5]})")

    conn.close()


if __name__ == "__main__":
    main()
