
#!/usr/bin/env bash

set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Unique environment for every integration test run.

TEST_DIR="$(mktemp -d)"

PROJECT="hireflow-ci-$(date +%s)-$$"

TEST_IMAGE="${PROJECT}-dashboard:local"

COMPOSE_READY=0


compose() {

    docker compose \
        --project-directory "$TEST_DIR" \
        --env-file "$TEST_DIR/.env" \
        -f "$TEST_DIR/compose.yaml" \
        -f "$TEST_DIR/compose.integration.yaml" \
        -p "$PROJECT" \
        "$@"
}


section() {

    printf '\n========================================\n'
    printf '%s\n' "$1"
    printf '========================================\n'
}


cleanup() {

    local result=$?

    trap - EXIT

    set +e

    section "Cleaning up integration test environment"

    if [ "$COMPOSE_READY" -eq 1 ]; then

        if [ "$result" -ne 0 ]; then

            echo "Integration testing failed."
            echo "Container status:"

            compose ps -a

        fi

        if ! compose down \
            --volumes \
            --remove-orphans \
            --timeout 15; then

            echo "ERROR: Docker cleanup failed."

            result=1

        fi

        if docker image inspect "$TEST_IMAGE" \
            > /dev/null 2>&1; then

            docker image rm "$TEST_IMAGE" \
                > /dev/null || result=1

        fi

    fi

    rm -rf -- "$TEST_DIR"

    if [ "$result" -eq 0 ]; then

        echo "Integration environment cleaned successfully."

        echo "ALL INTEGRATION TESTS PASSED"

    else

        echo "INTEGRATION TESTS FAILED"

    fi

    exit "$result"
}


trap cleanup EXIT

trap 'exit 130' INT

trap 'exit 143' TERM


section "1. Prepare isolated test environment"

cd "$ROOT"

echo "Test project: $PROJECT"

# Export only files tracked in the Git index.
# Ignored credentials and private exports are excluded.

git checkout-index \
    --all \
    --prefix="$TEST_DIR/"

cd "$TEST_DIR"

python3 scripts/setup_environment.py

printf 'N8N_PORT=5680\nDASHBOARD_PORT=8503\n' > .env

chmod 600 .env

# Give the integration dashboard its own image tag.

cat > compose.integration.yaml <<EOF
services:
  dashboard:
    image: ${TEST_IMAGE}
EOF

chmod 755 database database/init

chmod 644 database/init/01_schema.sql

chmod 755 database/init/02_permissions.sh

COMPOSE_READY=1

compose config --quiet

echo "PASS: Isolated environment prepared"


section "2. Build dashboard image"

compose build dashboard

echo "PASS: Dashboard image built"


section "3. Start application infrastructure"

compose up -d --wait --wait-timeout 240

compose ps

# Wait for n8n's readiness endpoint.

python3 - <<'PY'
import time
import urllib.request

url = "http://127.0.0.1:5680/healthz/readiness"

deadline = time.monotonic() + 120

while time.monotonic() < deadline:

    try:

        with urllib.request.urlopen(
            url,
            timeout=5,
        ) as response:

            if response.status == 200:

                print("PASS: n8n is ready")

                break

    except Exception:

        time.sleep(3)

else:

    raise SystemExit(
        "ERROR: n8n readiness check timed out"
    )
PY

echo "PASS: Application infrastructure started"


section "4. Verify PostgreSQL initialization"

compose exec -T postgres \
    psql \
    -U hireflow_app \
    -d hireflow \
    -v ON_ERROR_STOP=1 <<'SQL'

DO $$
DECLARE
    object_name TEXT;
    row_count BIGINT;
BEGIN

    FOREACH object_name IN ARRAY ARRAY[
        'emails',
        'processing_runs',
        'action_logs',
        'action_attempts',
        'system_alerts'
    ]
    LOOP

        IF to_regclass(
            'public.' || object_name
        ) IS NULL THEN

            RAISE EXCEPTION
                'Missing table: %',
                object_name;

        END IF;

        EXECUTE format(
            'SELECT COUNT(*) FROM public.%I',
            object_name
        )
        INTO row_count;

        IF row_count <> 0 THEN

            RAISE EXCEPTION
                'Expected empty table: %',
                object_name;

        END IF;

        RAISE NOTICE
            'PASS: Table % exists and is empty',
            object_name;

    END LOOP;


    FOREACH object_name IN ARRAY ARRAY[
        'register_action',
        'complete_action',
        'fail_action',
        'claim_retry',
        'reconcile_interrupted_action',
        'fail_action_validation'
    ]
    LOOP

        IF NOT EXISTS (
            SELECT 1
            FROM pg_proc p
            JOIN pg_namespace n
                ON n.oid = p.pronamespace
            WHERE n.nspname = 'public'
              AND p.proname = object_name
        ) THEN

            RAISE EXCEPTION
                'Missing function: %',
                object_name;

        END IF;

        RAISE NOTICE
            'PASS: Function % exists',
            object_name;

    END LOOP;


    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.views
        WHERE table_schema = 'public'
          AND table_name = 'stale_pending_actions'
    ) THEN

        RAISE EXCEPTION
            'Missing stale_pending_actions view';

    END IF;

    RAISE NOTICE
        'PASS: Monitoring view exists';


    IF NOT EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'hireflow_dashboard'
          AND rolcanlogin
          AND NOT rolsuper
          AND NOT rolcreatedb
          AND NOT rolcreaterole
          AND NOT rolreplication
          AND NOT rolbypassrls
    ) THEN

        RAISE EXCEPTION
            'Invalid dashboard database role';

    END IF;

    RAISE NOTICE
        'PASS: Dashboard role initialized correctly';

END
$$;

SQL

echo "PASS: PostgreSQL initialization verified"


section "5. Execute dashboard integration tests"

compose exec -T dashboard \
    bash run_tests.sh

echo "PASS: Dashboard integration tests"


section "6. Import public n8n workflows"

compose exec -T n8n \
    mkdir -p /tmp/hireflow-import

compose cp \
    workflows/. \
    n8n:/tmp/hireflow-import/

compose exec -T n8n \
    n8n import:workflow \
    --separate \
    --input=/tmp/hireflow-import/

echo "PASS: Workflow import completed"


section "7. Export imported workflows"

compose exec -T n8n \
    n8n export:workflow \
    --all \
    --pretty \
    --output=/tmp/hireflow-imported.json

compose cp \
    n8n:/tmp/hireflow-imported.json \
    "$TEST_DIR/imported.json"

echo "PASS: Imported workflows exported"


section "8. Verify imported workflow integrity"

python3 scripts/verify_import.py \
    "$TEST_DIR/imported.json"

echo "PASS: Workflow integrity verified"


section "9. Integration testing summary"

echo "PostgreSQL initialization: PASS"

echo "Dashboard integration tests: PASS"

echo "n8n workflow import: PASS"

echo "Workflow integrity verification: PASS"

echo "All application integration checks completed."

# The EXIT trap automatically cleans up the environment.
