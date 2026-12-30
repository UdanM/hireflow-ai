
from services.database import Database

class AnalyticsService:
    """Operational analytics for HireFlow AI."""

    def __init__(self, database=None):
        self.db = (
            database if database is not None
            else Database()
        )

    def get_overview(self):
        result = self.db.query("""
            SELECT
                (SELECT COUNT(*) FROM emails)
                    AS total_emails,

                (SELECT COUNT(*) FROM processing_runs)
                    AS processing_runs,

                (SELECT COUNT(*) FROM action_logs
                 WHERE status = 'COMPLETED')
                    AS completed_actions,

                (SELECT COUNT(*) FROM action_logs
                 WHERE status = 'FAILED')
                    AS failed_actions,

                (SELECT COUNT(*) FROM action_logs
                 WHERE status = 'PENDING')
                    AS pending_actions,

                (SELECT COUNT(*) FROM processing_runs
                 WHERE injection_detected = TRUE)
                    AS detected_injections,

                (SELECT COUNT(*) FROM processing_runs
                 WHERE authorized_action = 'MANUAL_REVIEW')
                    AS manual_reviews;
        """)

        return result.iloc[0].to_dict()

    def get_classification_distribution(self):
        return self.db.query("""
            SELECT
                predicted_category AS category,
                COUNT(*) AS count
            FROM processing_runs
            GROUP BY predicted_category
            ORDER BY count DESC;
        """)

    def get_action_distribution(self):
        return self.db.query("""
            SELECT
                authorized_action AS action,
                COUNT(*) AS count
            FROM processing_runs
            GROUP BY authorized_action
            ORDER BY count DESC;
        """)

    def get_daily_email_volume(self):
        return self.db.query("""
            SELECT
                DATE(
                    COALESCE(received_at, created_at)
                    AT TIME ZONE 'Europe/Berlin'
                ) AS date,
                COUNT(*) AS count
            FROM emails
            GROUP BY 1
            ORDER BY 1;
        """)

    def get_model_selection(self):
        return self.db.query("""
            SELECT
                selected_model AS model,
                COUNT(*) AS count
            FROM processing_runs
            GROUP BY selected_model
            ORDER BY count DESC;
        """)

    def get_recent_activity(self, limit=20):
        return self.db.query("""
            SELECT
                e.id AS email_id,
                p.predicted_category,
                p.selected_model,
                p.authorized_action,
                p.injection_detected,
                p.processing_status,
                p.processed_at
            FROM processing_runs p
            JOIN emails e
                ON e.id = p.email_id
            ORDER BY p.processed_at DESC
            LIMIT %s;
        """, (limit,))

    def get_action_status_distribution(self):
        return self.db.query("""
            SELECT
                status,
                COUNT(*) AS count
            FROM action_logs
            GROUP BY status
            ORDER BY count DESC;
        """)

    def get_failure_distribution(self):
        return self.db.query("""
            SELECT
                COALESCE(
                    failure_type, 'UNCLASSIFIED'
                ) AS failure_type,
                COUNT(*) AS count
            FROM action_attempts
            WHERE status IN ('FAILED', 'UNKNOWN')
            GROUP BY 1
            ORDER BY count DESC;
        """)

    def get_retry_queue(self):
        return self.db.query("""
            SELECT
                id AS action_id,
                action_type,
                status,
                attempt_count,
                max_attempts,
                failure_type,
                next_retry_at
            FROM action_logs
            WHERE status = 'FAILED'
                AND retryable = TRUE
                AND attempt_count < max_attempts
            ORDER BY next_retry_at;
        """)

    def get_recovery_statistics(self):
        result = self.db.query("""
            SELECT
                COUNT(*) FILTER (
                    WHERE attempt_count > 1
                ) AS retried_actions,

                COUNT(*) FILTER (
                    WHERE attempt_count > 1
                    AND status = 'COMPLETED'
                ) AS recovered_actions,

                COUNT(*) FILTER (
                    WHERE status = 'UNKNOWN'
                ) AS unknown_outcomes
            FROM action_logs;
        """)

        return result.iloc[0].to_dict()

    def get_stale_actions(self):
        return self.db.query("""
            SELECT
                action_id,
                action_type,
                status,
                attempt_count,
                max_attempts,
                last_attempt_at,
                pending_duration
            FROM stale_pending_actions
            ORDER BY last_attempt_at;
        """)

    def get_system_alerts(self):
        return self.db.query("""
            SELECT
                id,
                action_log_id,
                attempt_number,
                alert_type,
                created_at,
                sent_at
            FROM system_alerts
            ORDER BY created_at DESC
            LIMIT 100;
        """)