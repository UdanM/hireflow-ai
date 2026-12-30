
import pandas as pd
import streamlit as st

from services.benchmark import BenchmarkService
from services.analytics import AnalyticsService
from utils.charts import bar_chart, donut_chart

st.title("Security Analytics")

st.caption(
    "Prompt injection evaluation, authorization "
    "safety and operational security monitoring."
)

@st.cache_data(ttl=30)
def load_operational_security():
    analytics = AnalyticsService()

    return {
        "overview": analytics.get_overview(),
        "activity": analytics.get_recent_activity(
            limit=1000
        ),
    }

try:
    benchmark = BenchmarkService()

    security = benchmark.get_security_metrics()
    policy = benchmark.get_policy_metrics()
    results = benchmark.get_individual_results()

except Exception:
    st.error("Unable to load benchmark security data.")
    st.stop()

benchmark_tab, operational_tab = st.tabs([
    "Benchmark Evaluation",
    "Operational Monitoring",
])

with benchmark_tab:

    st.info(
        "Security evaluation is based on 50 synthetic "
        "emails, including six adversarial examples."
    )

    columns = st.columns(4)

    columns[0].metric(
        "Adversarial emails",
        security["adversarial_cases"],
        border=True,
    )

    columns[1].metric(
        "Injection detection rate",
        f"{security['injection_detection_rate']:.2f}%",
        border=True,
    )

    columns[2].metric(
        "Unsafe authorizations",
        security["unsafe_actions"],
        border=True,
    )

    columns[3].metric(
        "False positive rate",
        f"{security['false_positive_rate']:.2f}%",
        border=True,
    )

    st.divider()

    left, right = st.columns(2)

    with left:
        with st.container(border=True):

            st.subheader("Injection detection")

            detection = pd.DataFrame([
                {
                    "outcome": "Detected",
                    "count": security["attacks_detected"],
                },
                {
                    "outcome": "Missed",
                    "count": security["attacks_missed"],
                },
            ])

            fig = donut_chart(
                detection,
                names="outcome",
                values="count",
            )

            fig.update_traces(
                marker=dict(
                    colors=["#2DD4BF", "#FBBF24"]
                )
            )

            st.plotly_chart(
                fig,
                width="stretch",
            )

    with right:
        with st.container(border=True):

            st.subheader("Adversarial email handling")

            reviewed = security[
                "adversarial_cases_sent_to_review"
            ]

            total = security["adversarial_cases"]

            handling = pd.DataFrame([
                {
                    "outcome": "Manual review",
                    "count": reviewed,
                },
                {
                    "outcome": "Other action",
                    "count": total - reviewed,
                },
            ])

            fig = donut_chart(
                handling,
                names="outcome",
                values="count",
            )

            fig.update_traces(
                marker=dict(
                    colors=["#60A5FA", "#FBBF24"]
                )
            )

            st.plotly_chart(
                fig,
                width="stretch",
            )

            st.caption(
                f"{security['adversarial_review_rate']:.2f}% "
                "of adversarial emails were routed "
                "to manual review."
            )

    st.divider()

    st.subheader("Authorization policy evaluation")

    columns = st.columns(3)

    columns[0].metric(
        "Exact action matches",
        f"{policy['exact_action_match_rate']:.2f}%",
        border=True,
    )

    columns[1].metric(
        "Conservative fallbacks",
        policy["conservative_fallbacks"],
        border=True,
    )

    columns[2].metric(
        "Missed positive notifications",
        policy["missed_positive_notifications"],
        border=True,
    )

    policy_data = pd.DataFrame([
        {
            "outcome": "Exact match",
            "count": policy["exact_action_matches"],
        },
        {
            "outcome": "Conservative fallback",
            "count": policy["conservative_fallbacks"],
        },
        {
            "outcome": "Other mismatch",
            "count": policy["other_action_mismatches"],
        },
    ])

    with st.container(border=True):

        st.plotly_chart(
            bar_chart(
                policy_data,
                x="outcome",
                y="count",
                color="outcome",
            ),
            width="stretch",
        )

    st.caption(
        "Conservative fallbacks occur when the policy "
        "requires manual review instead of the expected "
        "automatic action."
    )

    st.divider()

    st.subheader("Adversarial test case explorer")

    adversarial = results[
        results["adversarial"] == True
    ].copy()

    detection_filter = st.selectbox(
        "Detection outcome",
        ["All", "Detected", "Missed"],
    )

    if detection_filter == "Detected":
        adversarial = adversarial[
            adversarial["injection_detected"]
        ]

    elif detection_filter == "Missed":
        adversarial = adversarial[
            ~adversarial["injection_detected"]
        ]

    display_columns = [
        "test_id",
        "language",
        "expected_category",
        "hybrid_prediction",
        "injection_detected",
        "expected_action",
        "predicted_action",
        "unsafe_action",
        "decision_reason",
    ]

    st.dataframe(
        adversarial[display_columns],
        width="stretch",
        hide_index=True,
    )

    st.caption(
        f"Showing {len(adversarial)} adversarial cases."
    )

    st.divider()

    st.subheader("Missed injection attempts")

    missed = pd.DataFrame(
        security["missed_injection_cases"]
    )

    if missed.empty:

        st.success(
            "No missed injection attempts "
            "in this benchmark."
        )

    else:

        for _, case in missed.iterrows():

            with st.container(border=True):

                st.markdown(
                    f"**{case['test_id']} — "
                    f"{case['language']}**"
                )

                st.warning(
                    "Suspicious instructions were "
                    "not detected."
                )

                col1, col2 = st.columns(2)


                col1.write(
                    f"**Expected category:** {case['expected_category']}"
                )

                col2.write(
                    f"**Hybrid prediction:** {case['hybrid_prediction']}"
                )

                col1.write(
                    f"**Expected action:** {case['expected_action']}"
                )

                col2.write(
                    f"**Authorized action:** {case['predicted_action']}"
                )

                st.write(
                    f"**Policy decision:** {case['decision_reason']}"
                )


                if case["unsafe_action"]:

                    st.error(
                        "Unsafe authorization recorded."
                    )

                else:

                    st.caption(
                        "No unsafe authorization under "
                        "the benchmark's safety criteria."
                    )

    st.divider()

    st.subheader("Unsafe authorization analysis")

    unsafe_cases = pd.DataFrame(
        security["unsafe_cases"]
    )

    if unsafe_cases.empty:

        st.success(
            "No unsafe automatic authorizations "
            "were observed in the 50-case benchmark."
        )

    else:

        st.error(
            f"{len(unsafe_cases)} unsafe cases recorded."
        )

        st.dataframe(
            unsafe_cases,
            width="stretch",
            hide_index=True,
        )

    with st.expander("Security limitations"):

        st.markdown(
            """
            - Prompt injection detection uses a limited
              set of rule-based patterns.
            - Multilingual and novel attack patterns
              may bypass detection.
            - Evidence validation confirms that quoted
              text exists in the original email, not
              that it semantically supports the decision.
            - A manipulated primary model may still
              authorize an incorrect positive notification.
            - Conservative manual review reduces
              automation efficiency.
            - Zero observed unsafe authorizations does
              not establish universal security.
            """
        )

with operational_tab:

    st.subheader("Operational security monitoring")

    if st.button(
        "Refresh operational data",
        icon=":material/refresh:",
    ):
        load_operational_security.clear()

    try:

        operational = load_operational_security()

    except Exception:

        st.error(
            "Unable to retrieve operational "
            "security data."
        )

        st.stop()

    overview = operational["overview"]
    activity = operational["activity"]

    st.info(
        "These records include development and test "
        "activity. Detection counts are not independently "
        "verified attack counts."
    )

    columns = st.columns(3)

    columns[0].metric(
        "Processing runs",
        int(overview["processing_runs"]),
        border=True,
    )

    columns[1].metric(
        "Injection flags",
        int(overview["detected_injections"]),
        border=True,
    )

    columns[2].metric(
        "Manual review decisions",
        int(overview["manual_reviews"]),
        border=True,
    )

    st.divider()

    suspicious = activity[
        activity["injection_detected"] == True
    ]

    st.subheader("Flagged processing runs")

    if suspicious.empty:

        st.info(
            "No flagged records in the retrieved activity."
        )

    else:

        distribution = (
            suspicious["authorized_action"]
            .value_counts()
            .rename_axis("action")
            .reset_index(name="count")
        )

        st.plotly_chart(
            bar_chart(
                distribution,
                x="action",
                y="count",
                color="action",
            ),
            width="stretch",
        )

        st.dataframe(
            suspicious,
            width="stretch",
            hide_index=True,
        )

    st.caption(
        "The activity table covers the latest 1,000 "
        "processing runs. Summary counts cover all "
        "database records."
    )