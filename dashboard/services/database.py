
import os
from contextlib import contextmanager
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

BASE_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BASE_DIR / ".env")

class Database:
    """Read-only PostgreSQL access for HireFlow analytics."""

    def __init__(self):
        self.config = {
            "host": os.getenv("DB_HOST"),
            "port": int(os.getenv("DB_PORT", "5432")),
            "dbname": os.getenv("DB_NAME"),
            "user": os.getenv("DB_USER"),
            "password": os.getenv("DB_PASSWORD"),
            "connect_timeout": 5,
            "options": (
                "-c default_transaction_read_only=on "
                "-c statement_timeout=10000"
            ),
            "row_factory": dict_row,
        }

        required = ["host", "dbname", "user", "password"]

        missing = [
            field for field in required
            if not self.config[field]
        ]

        if missing:
            raise ValueError(
                f"Missing database configuration: {missing}"
            )

    @contextmanager
    def connection(self):
        with psycopg.connect(**self.config) as conn:
            yield conn

    def query(self, sql, params=None):
        """Execute a query and return a Pandas DataFrame."""

        with self.connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql, params)

                columns = [
                    column.name
                    for column in cursor.description
                ]

                records = cursor.fetchall()

        return pd.DataFrame(records, columns=columns)

    def check_connection(self):
        """Verify connectivity and database identity."""

        result = self.query("""
            SELECT
                current_database() AS database_name,
                current_user AS connected_user,
                current_setting(
                    'transaction_read_only'
                ) AS read_only,
                NOW() AS server_time;
        """)

        return result.iloc[0].to_dict()