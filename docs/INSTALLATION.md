
# Installation Guide

This guide describes how to deploy HireFlow AI using Docker
Compose in an isolated local environment.

## 1. Prerequisites

Required:

- Git
- Docker Engine or Docker Desktop
- Docker Compose v2
- Python 3.12 or newer

Required for live AI classification:

- Ollama
- DeepSeek R1 7B
- Google AI Studio API access

Required for live email processing and notifications:

- Google Cloud project with Gmail API enabled
- Gmail OAuth 2.0 credentials
- Telegram bot and destination chat

The infrastructure and automated integration tests can run
without external service credentials.

## 2. Verify Dependencies

```bash
git --version
docker --version
docker compose version
python3 --version
```

On Windows, the commands in this guide can be executed
through WSL with Docker integration enabled.

## 3. Obtain the Source Code

Clone the HireFlow AI repository using its GitHub clone URL,
then enter the repository directory.

All subsequent commands assume that the current working
directory is the repository root.

## 4. Generate Environment Configuration

```bash
python3 scripts/setup_environment.py
```

This script generates:

- postgres.env
- dashboard/.env

The database passwords are generated using Python's
cryptographically secure secrets module.

The script refuses to overwrite existing environment files.

Do not commit these files or share their contents.

## 5. Configure Local Ports

The default public installation uses:

| Service | Host port | Container port |
|---|---:|---:|
| n8n | 5679 | 5678 |
| Streamlit | 8502 | 8501 |
| PostgreSQL | Not published | 5432 |

To override the published ports, create a root .env file:

```dotenv
N8N_PORT=5679
DASHBOARD_PORT=8502
```

The application interfaces are bound to localhost.

## 6. Validate the Deployment Configuration

```bash
docker compose config --quiet
```

Ensure that the database initialization files are readable
and the initialization shell script is executable:

```bash
chmod 755 database database/init
chmod 644 database/init/01_schema.sql
chmod 755 database/init/02_permissions.sh
```

## 7. Start the Application

```bash
docker compose up -d --build --wait --wait-timeout 240
```

Inspect the running services:

```bash
docker compose ps
```

The deployment contains:

- PostgreSQL database
- n8n workflow orchestration service
- Streamlit analytics dashboard

The database schema and dashboard role are initialized
automatically when a new PostgreSQL data volume is created.

## 8. Access the Application

Open the following addresses:

- n8n: http://localhost:5679
- Dashboard: http://localhost:8502

Create a local n8n owner account when prompted.

The dashboard initially displays historical synthetic
benchmark results and empty operational statistics.

## 9. Import the Workflows

Import the seven public workflow configurations:

```bash
docker compose exec -T n8n \
    mkdir -p /tmp/hireflow-import

docker compose cp \
    workflows/. \
    n8n:/tmp/hireflow-import/

docker compose exec -T n8n \
    n8n import:workflow \
    --separate \
    --input=/tmp/hireflow-import/
```

Restart n8n:

```bash
docker compose restart n8n
```

The workflows should appear in the n8n interface.

They are distributed without credential bindings and
remain inactive until configured.

Do not activate them at this stage.

## 10. Verify Workflow Import

```bash
docker compose exec -T n8n \
    n8n export:workflow \
    --all \
    --pretty \
    --output=/tmp/hireflow-imported.json

docker compose cp \
    n8n:/tmp/hireflow-imported.json \
    /tmp/hireflow-imported.json

python3 scripts/verify_import.py \
    /tmp/hireflow-imported.json
```

Expected result:

    ALL IMPORT VERIFICATION CHECKS PASSED

This verification is intended for a fresh installation
before credentials or configuration placeholders have
been modified.

Remove the temporary export after verification:

```bash
rm -f /tmp/hireflow-imported.json

docker compose exec -T n8n \
    rm -rf /tmp/hireflow-import \
    /tmp/hireflow-imported.json
```

## 11. Configure External Services

Follow [CONFIGURATION.md](CONFIGURATION.md) before enabling
live email processing.

## 12. Run Automated Tests

Unit and regression tests:

```bash
python3 -m unittest discover \
    -s tests \
    -p 'test_*.py' \
    -v
```

Dashboard tests against the running installation:

```bash
docker compose exec -T dashboard \
    bash run_tests.sh
```

Complete isolated integration testing:

```bash
bash scripts/run_integration_tests.sh
```

The integration script requires a Git checkout and uses
the tracked Git index as its source snapshot.

It creates temporary Docker resources and uses ports
5680 and 8503.

Ensure these ports are available before running the suite.

## 13. Install a Published Dashboard Image

Once a versioned dashboard image has been published and
made accessible, its reference can be obtained from the
corresponding GitHub release.

Set HIREFLOW_DASHBOARD_IMAGE to that image reference.

Then execute:

```bash
docker compose \
    -f compose.yaml \
    -f compose.release.yaml \
    up -d --no-build
```

The standard source-based installation remains available.

## 14. Stop and Restart the Application

Stop services while preserving application data:

```bash
docker compose stop
```

Restart services:

```bash
docker compose up -d --wait
```

Remove containers while preserving named volumes:

```bash
docker compose down
```

Do not use docker compose down --volumes unless you
intentionally want to delete the installation's stored
database and n8n data.

## 15. Troubleshooting

### Database initialization fails

Check the database container logs:

```bash
docker compose logs --tail=100 postgres
```

Verify initialization file permissions and environment
configuration.

Initialization scripts execute only when PostgreSQL
creates a new database data directory.

### Dashboard cannot connect

Verify that PostgreSQL is healthy and the dashboard
environment configuration uses postgres as its host.

```bash
docker compose ps
docker compose logs --tail=100 dashboard
```

### Port already in use

Change N8N_PORT or DASHBOARD_PORT in the root .env file.

If the n8n port changes, the Gmail OAuth redirect URI
must be configured accordingly.

### Local AI inference fails

Verify Ollama is running and the required model is
available.

See CONFIGURATION.md for details.

### Insufficient system resources

Running n8n, PostgreSQL, Streamlit and local AI inference
simultaneously may require significant memory.

Avoid running multiple application stacks unnecessarily
on memory-constrained systems.
