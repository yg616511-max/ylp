#!/usr/bin/env bash
set -e

cd /root/YLPay

# Run Alembic upgrade head (creates tables if not exist)
alembic -c alembic/alembic.ini upgrade head

echo "Database migration completed."