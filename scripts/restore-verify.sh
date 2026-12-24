#!/usr/bin/env bash
# Restores a dump into a scratch database and proves nothing changed (counts and ledger/inventory totals).
# Usage: PGHOST=… PGUSER=postgres PGPASSWORD=… ./scripts/restore-verify.sh backups/businessflow-YYYYMMDD-HHMMSS.dump
set -euo pipefail
DUMP="$1"; MANIFEST="${DUMP%.dump}.manifest"; SCRATCH="bf_restore_check_$$"
[ -f "$MANIFEST" ] || { echo "Missing manifest $MANIFEST" >&2; exit 2; }
createdb "$SCRATCH"; trap 'dropdb --if-exists "$SCRATCH"' EXIT
pg_restore --no-owner --dbname "$SCRATCH" "$DUMP"
psql -At "$SCRATCH" -c "SELECT 'journal_lines',count(*),coalesce(sum(debit),0),coalesce(sum(credit),0) FROM journal_lines
 UNION ALL SELECT 'sales_invoices',count(*),coalesce(sum(total),0),0 FROM sales_invoices
 UNION ALL SELECT 'purchase_invoices',count(*),coalesce(sum(total),0),0 FROM purchase_invoices
 UNION ALL SELECT 'stock_movements',count(*),coalesce(sum(total_cost),0),0 FROM stock_movements
 UNION ALL SELECT 'inventory_value',count(*),coalesce(sum(total_value),0),0 FROM inventory_balances
 UNION ALL SELECT 'users',count(*),0,0 FROM users ORDER BY 1;" > "/tmp/$SCRATCH.manifest"
if diff -u "$MANIFEST" "/tmp/$SCRATCH.manifest"; then echo "RESTORE VERIFIED: balances and record counts are identical."; else echo "MISMATCH after restore" >&2; exit 1; fi
rm -f "/tmp/$SCRATCH.manifest"
