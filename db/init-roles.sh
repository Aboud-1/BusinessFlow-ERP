#!/usr/bin/env bash
# Creates the least-privilege role split: bf_owner (migrations) / bf_app (runtime). Runs once on first DB start.
set -euo pipefail
: "${BF_OWNER_PASSWORD:?}" "${BF_APP_PASSWORD:?}"
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres <<SQL
CREATE ROLE bf_owner LOGIN PASSWORD '${BF_OWNER_PASSWORD}';
CREATE ROLE bf_app   LOGIN PASSWORD '${BF_APP_PASSWORD}';
CREATE DATABASE businessflow      OWNER bf_owner;
CREATE DATABASE businessflow_test OWNER bf_owner;
SQL
for db in businessflow businessflow_test; do
psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$db" <<SQL
REVOKE ALL ON DATABASE $db FROM PUBLIC;
GRANT CONNECT ON DATABASE $db TO bf_app;
ALTER SCHEMA public OWNER TO bf_owner;
GRANT USAGE ON SCHEMA public TO bf_app;
-- Database-wide (not IN SCHEMA) so they survive DROP/CREATE SCHEMA public used by the test suite.
ALTER DEFAULT PRIVILEGES FOR ROLE bf_owner GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO bf_app;
ALTER DEFAULT PRIVILEGES FOR ROLE bf_owner GRANT USAGE, SELECT ON SEQUENCES TO bf_app;
ALTER DEFAULT PRIVILEGES FOR ROLE bf_owner GRANT USAGE ON SCHEMAS TO bf_app;
SQL
done
