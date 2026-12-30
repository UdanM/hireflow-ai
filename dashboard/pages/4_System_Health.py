
import streamlit as st

from services.database import Database
from services.analytics import AnalyticsService
from utils.charts import bar_chart, donut_chart

st.title("System Health")

st.caption(
    "Monitor action execution, failures, retries "
    "and system alerts."
)

@st.cache_data(ttl=30)
def load_health():

    database = Database()
    analytics = AnalyticsService(database)

    return {
        "connection":
            database.check_connection(),

        "overview":
            analytics.get_overview(),

        "action_status":
            analytics.get_action_status_distribution(),

        "failures":
            analytics.get_failure_distribution(),

        "recovery":
            analytics.get_recovery_statistics(),

        "retry_queue":
            analytics.get_retry_queue(),

        "stale_actions":
            analytics.get_stale_actions(),

        "alerts":
            analytics.get_system_alerts(),
    }

if st.button(
    "Refresh system health",
    icon=":material/refresh:",
):
    load_health.clear()

try:

    data = load_health()

except Exception:

    st.error(
        "Unable to retrieve system health data. "
        "Check PostgreSQL connectivity."
    )

    st.stop()

connection = data["connection"]
overview = data["overview"]
recovery = data["recovery"]

st.success("PostgreSQL connection established.")


with st.expander("Database connection details"):

    col1, col2 = st.columns(2)

    col1.write(
        f"**Database:** {connection['database_name']}"
    )

    col2.write(
        f"**Connected user:** {connection['connected_user']}"
    )

    col1.write(
        f"**Read-only transaction:** {connection['read_only']}"
    )

    col2.write(
        f"**Last data retrieval:** {connection['server_time']}"
    )


st.caption(
    "Database connectivity does not establish that "
    "Gmail, Gemini, Ollama or n8n are currently healthy."
)

st.divider()

st.subheader("Action execution")

columns = st.columns(4)

columns[0].metric(
    "Completed",
    int(overview["completed_actions"]),
    border=True,
)

columns[1].metric(
    "Failed",
    int(overview["failed_actions"]),
    border=True,
)

columns[2].metric(
    "Pending",
    int(overview["pending_actions"]),
    border=True,
)

columns[3].metric(
    "Unknown outcomes",
    int(recovery["unknown_outcomes"]),
    border=True,
)

status_data = data["action_status"]

total_actions = int(
    status_data["count"].sum()
)

completed = int(
    overview["completed_actions"]
)

completion_rate = (
    completed / total_actions * 100
    if total_actions > 0
    else None
)

with st.container(border=True):

    left, right = st.columns([1, 2])

    with left:

        st.metric(
            "Action completion rate",
            (
                f"{completion_rate:.2f}%"
                if completion_rate is not None
                else "N/A"
            ),
        )

        st.metric(
            "Registered actions",
            total_actions,
        )

        st.caption(
            "Completed actions divided by all "
            "registered actions, including KEEP."
        )

    with right:

        if status_data.empty:

            st.info("No action records available.")

        else:

            st.plotly_chart(
                donut_chart(
                    status_data,
                    names="status",
                    values="count",
                ),
                width="stretch",
            )

st.divider()

st.subheader("Failure analysis")

failures = data["failures"]

with st.container(border=True):

    if failures.empty:

        st.info(
            "No failed or unknown action attempts "
            "have been recorded."
        )

    else:

        st.plotly_chart(
            bar_chart(
                failures,
                x="failure_type",
                y="count",
                color="failure_type",
            ),
            width="stretch",
        )

        st.dataframe(
            failures,
            width="stretch",
            hide_index=True,
        )

    st.caption(
        "Failure counts represent recorded action "
        "attempts, not necessarily distinct emails. "
        "Historical failures before attempt logging "
        "was introduced may not appear here."
    )

st.divider()

st.subheader("Recovery and fault tolerance")

retried = int(recovery["retried_actions"])

recovered = int(recovery["recovered_actions"])

recovery_rate = (
    recovered / retried * 100
    if retried > 0
    else None
)

columns = st.columns(3)

columns[0].metric(
    "Retried actions",
    retried,
    border=True,
)

columns[1].metric(
    "Recovered actions",
    recovered,
    border=True,
)

columns[2].metric(
    "Recovery rate",
    (
        f"{recovery_rate:.2f}%"
        if recovery_rate is not None
        else "N/A"
    ),
    border=True,
)

st.caption(
    "Recovered actions are completed actions with "
    "more than one recorded attempt."
)

st.divider()

queue_tab, stale_tab, alerts_tab = st.tabs([
    "Retry Queue",
    "Stale Actions",
    "System Alerts",
])

with queue_tab:

    queue = data["retry_queue"]

    st.subheader("Retry queue")

    st.metric(
        "Actions awaiting retry",
        len(queue),
        border=True,
    )

    if queue.empty:

        st.success(
            "No retryable failed actions "
            "are currently queued."
        )

    else:

        st.warning(
            f"{len(queue)} actions are awaiting retry."
        )

        st.dataframe(
            queue,
            width="stretch",
            hide_index=True,
        )

    st.caption(
        "Only eligible Gmail label operations "
        "are automatically retried. The queue may "
        "include actions scheduled for a future retry."
    )

with stale_tab:

    stale = data["stale_actions"]

    st.subheader("Stale pending actions")

    st.metric(
        "Stale actions",
        len(stale),
        border=True,
    )

    if stale.empty:

        st.success(
            "No stale pending actions were detected."
        )

    else:

        st.warning(
            f"{len(stale)} actions require investigation."
        )

        display = stale.copy()

        if "pending_duration" in display.columns:

            display["pending_duration"] = (
                display["pending_duration"].astype(str)
            )

        st.dataframe(
            display,
            width="stretch",
            hide_index=True,
        )

        st.info(
            "Confirm that the original n8n execution "
            "has stopped before manually reconciling "
            "an interrupted action."
        )

    st.caption(
        "Stale actions are pending operations that "
        "have exceeded the configured 30-minute threshold."
    )

with alerts_tab:

    alerts = data["alerts"]

    st.subheader("System alert history")

    st.metric(
        "Retrieved alerts",
        len(alerts),
        border=True,
    )

    if alerts.empty:

        st.info(
            "No persisted system alert records "
            "are currently available."
        )

    else:

        display = alerts.copy()

        display["delivery_status"] = (
            display["sent_at"]
            .notna()
            .map({
                True: "SENT",
                False: "NOT RECORDED",
            })
        )

        st.dataframe(
            display,
            width="stretch",
            hide_index=True,
        )

    st.caption(
        "Displays up to 100 persisted monitoring alerts. "
        "This is not a complete history of every "
        "Telegram notification or workflow error."
    )

st.divider()

with st.expander("Reliability architecture"):

    st.markdown(
        """
        **Duplicate prevention**

        Unique email identifiers and action constraints
        prevent repeated registration of the same
        email action.

        **Retry management**

        Transient Gmail failures can be retried using
        bounded attempts and delayed retry scheduling.

        **Interrupted execution recovery**

        Stale pending actions can be reconciled after
        confirming that the original execution stopped.

        **Unknown outcomes**

        Ambiguous notification failures are not
        automatically retried because the original
        message may already have been delivered.

        **Monitoring**

        Scheduled monitoring detects stale actions.
        Workflow error notifications provide additional
        visibility into execution failures.

        **Read-only dashboard**

        This interface observes database state without
        performing recovery operations or modifying
        production records.
        """
    )

st.caption(
    "Operational data includes historical test records. "
    "Statistics are cached for 30 seconds."
)