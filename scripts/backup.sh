#!/usr/bin/env bash
# Consistent PostgreSQL backup of the BusinessFlow database + a small checksum manifest used by restore-verify.sh.
# Usage: PGHOST=… PGUSER=bf_owner PGPASSWORD=… ./scripts/backup.sh [db_name] [out_dir]
set -euo pipefail
DB="${1:-businessflow}"; OUT="${2:-./backups}"; STAMP="$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
pg_dump --format=custom --no-owner --file "$OUT/$DB-$STAMP.dump" "$DB"
# Fingerprint of the financial state: row counts + ledger totals. Compared after a restore.
psql -At "$DB" -c "SELECT 'journal_lines',count(*),coalesce(sum(debit),0),coalesce(sum(credit),0) FROM journal_lines
 UNION ALL SELECT 'sales_invoices',count(*),coalesce(sum(total),0),0 FROM sales_invoices
 UNION ALL SELECT 'purchase_invoices',count(*),coalesce(sum(total),0),0 FROM purchase_invoices
 UNION ALL SELECT 'stock_movements',count(*),coalesce(sum(total_cost),0),0 FROM stock_movements
 UNION ALL SELECT 'inventory_value',count(*),coalesce(sum(total_value),0),0 FROM inventory_balances
 UNION ALL SELECT 'users',count(*),0,0 FROM users ORDER BY 1;" > "$OUT/$DB-$STAMP.manifest"
echo "Backup: $OUT/$DB-$STAMP.dump"; echo "Manifest: $OUT/$DB-$STAMP.manifest"
