
"""Generate local database credentials for HireFlow AI."""

import os
import secrets
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

POSTGRES_ENV = ROOT / "postgres.env"
DASHBOARD_ENV = ROOT / "dashboard" / ".env"


def write_private_file(path: Path, content: str) -> None:
    """Create a new file with owner-only permissions."""

    descriptor = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )

    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(content)


def main() -> None:
    if POSTGRES_ENV.exists() or DASHBOARD_ENV.exists():
        raise SystemExit(
            "Environment files already exist. "
            "Existing credentials will not be overwritten."
        )

    postgres_password = secrets.token_hex(24)
    dashboard_password = secrets.token_hex(24)

    postgres_content = (
        "POSTGRES_DB=hireflow\n"
        "POSTGRES_USER=hireflow_app\n"
        f"POSTGRES_PASSWORD={postgres_password}\n"
        f"DASHBOARD_DB_PASSWORD={dashboard_password}\n"
    )

    dashboard_content = (
        "DB_HOST=postgres\n"
        "DB_PORT=5432\n"
        "DB_NAME=hireflow\n"
        "DB_USER=hireflow_dashboard\n"
        f"DB_PASSWORD={dashboard_password}\n"
    )

    created = []

    try:
        write_private_file(POSTGRES_ENV, postgres_content)
        created.append(POSTGRES_ENV)

        write_private_file(DASHBOARD_ENV, dashboard_content)
        created.append(DASHBOARD_ENV)

    except OSError:
        for path in created:
            path.unlink(missing_ok=True)
        raise

    print("HireFlow environment configuration created.")
    print("Database passwords generated securely.")
    print("Existing credentials were not overwritten.")


if __name__ == "__main__":
    main()
