
from services.database import Database
from services.benchmark import BenchmarkService
from services.analytics import AnalyticsService

def main():
    print("\n=== BENCHMARK SERVICE ===")

    benchmark = BenchmarkService()

    print(benchmark.get_summary())
    print(benchmark.get_model_comparison())

    assert len(benchmark.get_individual_results()) == 50

    assert benchmark.get_summary()["hybrid_accuracy"] == 90

    print("Benchmark service: PASS")

    print("\n=== DATABASE CONNECTION ===")

    database = Database()
    connection = database.check_connection()

    print(connection)

    assert connection["database_name"] == "hireflow"

    assert connection["connected_user"] == (
        "hireflow_dashboard"
    )

    assert connection["read_only"] == "on"

    print("Database connection: PASS")

    print("\n=== DATABASE PERMISSIONS ===")

    permissions = database.query("""
        SELECT
            has_table_privilege(
                current_user, 'emails', 'SELECT'
            ) AS can_read,

            has_table_privilege(
                current_user, 'emails', 'INSERT'
            ) AS can_insert,

            has_table_privilege(
                current_user, 'emails', 'UPDATE'
            ) AS can_update,

            has_table_privilege(
                current_user, 'emails', 'DELETE'
            ) AS can_delete;
    """).iloc[0]

    print(permissions.to_dict())

    assert permissions["can_read"]
    assert not permissions["can_insert"]
    assert not permissions["can_update"]
    assert not permissions["can_delete"]

    print("Database permissions: PASS")

    print("\n=== ANALYTICS SERVICE ===")

    analytics = AnalyticsService(database)

    print(analytics.get_overview())

    queries = [
        analytics.get_classification_distribution,
        analytics.get_action_distribution,
        analytics.get_daily_email_volume,
        analytics.get_model_selection,
        analytics.get_recent_activity,
        analytics.get_action_status_distribution,
        analytics.get_failure_distribution,
        analytics.get_retry_queue,
        analytics.get_recovery_statistics,
        analytics.get_stale_actions,
        analytics.get_system_alerts,
    ]

    for query in queries:
        query()
        print(f"{query.__name__}: PASS")

    print("\nALL SERVICE TESTS PASSED")

if __name__ == "__main__":
    main()