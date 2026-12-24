#!/usr/bin/env bash
# Prints fresh random secrets. Usage: ./scripts/gen-secrets.sh >> .env.compose
set -euo pipefail
r() { python3 -c "import secrets;print(secrets.token_hex(${1:-24}))"; }
echo "POSTGRES_PASSWORD=$(r)"
echo "BF_OWNER_PASSWORD=$(r)"
echo "BF_APP_PASSWORD=$(r)"
echo "JWT_SECRET=$(r 32)"
echo "ADMIN_PASSWORD=$(r 12)"
