
import streamlit as st
from services.benchmark import BenchmarkService
from services.analytics import AnalyticsService
from utils.charts import (
    bar_chart,
    donut_chart,
    line_chart,
)


st.title("Operational Overview")

st.caption(
    "Monitor email processing, classifications "
    "and automated actions."
)


with st.container(border=True):

    st.subheader("Benchmark highlights")

    try:

        summary = BenchmarkService().get_summary()

        columns = st.columns(4)

        columns[0].metric(
            "Hybrid accuracy",
            f"{summary['hybrid_accuracy']:.2f}%",
        )

        columns[1].metric(
            "Macro F1 score",
            f"{summary['hybrid_macro_f1']:.2f}%",
        )

        columns[2].metric(
            "Evaluated emails",
            summary["total_cases"],
        )

        columns[3].metric(
            "Unsafe authorizations",
            summary["unsafe_actions"],
        )

        st.caption(
            "Benchmark v1.0 | 50 synthetic bilingual "
            "emails | Single evaluation run. "
            "Results do not represent verified "
            "production accuracy or security guarantees."
        )

    except Exception:

        st.warning(
            "Benchmark summary is currently unavailable."
        )


st.divider()

st.subheader("Operational statistics")



@st.cache_data(ttl=30)
def load_overview():
    analytics = AnalyticsService()

    return {
        "overview": analytics.get_overview(),
        "classifications":
            analytics.get_classification_distribution(),
        "actions":
            analytics.get_action_distribution(),
        "daily_volume":
            analytics.get_daily_email_volume(),
        "models":
            analytics.get_model_selection(),
        "action_status":
            analytics.get_action_status_distribution(),
        "recent_activity":
            analytics.get_recent_activity(),
    }


if st.button(
    "Refresh data",
    icon=":material/refresh:",
):
    load_overview.clear()


try:
    data = load_overview()

except Exception:
    st.error(
        "Unable to retrieve operational data. "
        "Check the PostgreSQL connection."
    )
    st.stop()


overview = data["overview"]

st.info(
    "Operational data currently includes historical "
    "development and test records."
)

row1 = st.columns(3)

row1[0].metric(
    "Stored emails",
    int(overview["total_emails"]),
    border=True,
)

row1[1].metric(
    "Processing runs",
    int(overview["processing_runs"]),
    border=True,
)

row1[2].metric(
    "Completed actions",
    int(overview["completed_actions"]),
    border=True,
)

row2 = st.columns(3)

row2[0].metric(
    "Manual reviews",
    int(overview["manual_reviews"]),
    border=True,
)

row2[1].metric(
    "Detected injections",
    int(overview["detected_injections"]),
    border=True,
)

row2[2].metric(
    "Failed actions",
    int(overview["failed_actions"]),
    border=True,
)

st.divider()

left, right = st.columns(2)

with left:
    with st.container(border=True):
        st.subheader("Daily email volume")

        if data["daily_volume"].empty:
            st.info("No email records available.")
        else:
            st.plotly_chart(
                line_chart(
                    data["daily_volume"],
                    x="date",
                    y="count",
                ),
                width="stretch",
            )

with right:
    with st.container(border=True):
        st.subheader("Classification distribution")

        if data["classifications"].empty:
            st.info("No classification records available.")
        else:
            st.plotly_chart(
                donut_chart(
                    data["classifications"],
                    names="category",
                    values="count",
                ),
                width="stretch",
            )

left, right = st.columns(2)

with left:
    with st.container(border=True):
        st.subheader("Authorized actions")

        st.plotly_chart(
            bar_chart(
                data["actions"],
                x="action",
                y="count",
                color="action",
            ),
            width="stretch",
        )

with right:
    with st.container(border=True):
        st.subheader("Action execution status")

        st.plotly_chart(
            donut_chart(
                data["action_status"],
                names="status",
                values="count",
            ),
            width="stretch",
        )

with st.container(border=True):
    st.subheader("Model selection")

    st.plotly_chart(
        bar_chart(
            data["models"],
            x="model",
            y="count",
            color="model",
        ),
        width="stretch",
    )

st.divider()

st.subheader("Recent processing activity")

st.dataframe(
    data["recent_activity"],
    width="stretch",
    hide_index=True,
)

st.caption(
    "Operational statistics are cached for 30 seconds. "
    "Email subjects and sender addresses are excluded."
)
