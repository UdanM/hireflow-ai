
#!/usr/bin/env bash

set -euo pipefail

: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_DB:?POSTGRES_DB is required}"
: "${DASHBOARD_DB_PASSWORD:?DASHBOARD_DB_PASSWORD is required}"

psql \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    --set ON_ERROR_STOP=1 <<'SQL'

\getenv dashboard_password DASHBOARD_DB_PASSWORD

BEGIN;

CREATE ROLE hireflow_dashboard
    WITH LOGIN
    PASSWORD :'dashboard_password'
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

ALTER ROLE hireflow_dashboard
    SET default_transaction_read_only = on;

GRANT CONNECT ON DATABASE hireflow
    TO hireflow_dashboard;

REVOKE CREATE ON SCHEMA public FROM PUBLIC;

GRANT USAGE ON SCHEMA public
    TO hireflow_dashboard;

GRANT SELECT ON TABLE
    public.emails,
    public.processing_runs,
    public.action_logs,
    public.action_attempts,
    public.system_alerts,
    public.stale_pending_actions
TO hireflow_dashboard;

REVOKE EXECUTE ON ALL FUNCTIONS
    IN SCHEMA public
    FROM PUBLIC;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

COMMIT;

SQL

echo "HireFlow database permissions initialized."
