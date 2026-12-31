#!/usr/bin/env bash
set -e
echo "Creating directories..."
mkdir -p /root/YLPay/backend/app /root/YLPay/backend/app/api/v1 /root/YLPay/backend/core /root/YLPay/backend/services /root/YLPay/backend/utils /root/YLPay/backend/alembic/versions /root/YLPay/frontend/lib/routes /root/YLPay/frontend/lib/models /root/YLPay/frontend/lib/providers /root/YLPay/frontend/lib/widgets /root/YLPay/frontend/db/migrations /root/YLPay/db/migrations
echo "Directories created."
echo "Setup completed."