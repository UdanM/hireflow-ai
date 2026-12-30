
import pandas as pd
import streamlit as st

from services.benchmark import BenchmarkService
from utils.charts import (
    bar_chart,
    confusion_matrix_chart,
)


st.title("AI Performance")

st.caption(
    "Comparative evaluation of Gemini, DeepSeek "
    "and the HireFlow hybrid classifier."
)


@st.cache_data
def load_benchmark():
    return BenchmarkService()


try:
    benchmark = load_benchmark()
    report = benchmark.report

except Exception:
    st.error("Unable to load benchmark results.")
    st.stop()


comparison = benchmark.get_model_comparison()
validation = benchmark.get_validation_metrics()

st.info(
    f"Benchmark v{report['dataset_version']} | "
    f"{report['total_test_cases']} synthetic test emails | "
    "English and German | Single evaluation run"
)

columns = st.columns(3)

for column, model in zip(
    columns,
    ["gemini", "deepseek", "hybrid"],
):
    metrics = report["classification"][model]

    column.metric(
        f"{model.title()} accuracy",
        f"{metrics['accuracy']:.2f}%",
        border=True,
    )

st.divider()

with st.container(border=True):
    st.subheader("Model comparison")

    selected_metric = st.selectbox(
        "Evaluation metric",
        options=[
            "accuracy",
            "precision",
            "recall",
            "f1_score",
        ],
        format_func=lambda value: (
            value.replace("_", " ").title()
        ),
    )

    st.plotly_chart(
        bar_chart(
            comparison,
            x="model",
            y=selected_metric,
            color="model",
            percentage=True,
        ),
        width="stretch",
    )

    st.dataframe(
        comparison,
        width="stretch",
        hide_index=True,
    )

st.subheader("Response validation")

columns = st.columns(3)

columns[0].metric(
    "Gemini validation rate",
    f"{validation['gemini_validation_rate']}%",
    border=True,
)

columns[1].metric(
    "DeepSeek validation rate",
    f"{validation['deepseek_validation_rate']}%",
    border=True,
)

columns[2].metric(
    "Agreement when both valid",
    f"{validation['agreement_when_both_valid']}%",
    border=True,
)

st.caption(
    "Invalid responses count as incorrect in the "
    "individual model accuracy measurements."
)

st.divider()

with st.container(border=True):
    st.subheader("Category performance")

    category_metrics = benchmark.get_category_metrics()

    category_metric = st.selectbox(
        "Category evaluation metric",
        ["recall", "precision", "f1_score"],
        format_func=lambda value: (
            value.replace("_", " ").title()
        ),
    )

    st.plotly_chart(
        bar_chart(
            category_metrics,
            x="category",
            y=category_metric,
            color="model",
            percentage=True,
        ),
        width="stretch",
    )

with st.container(border=True):
    st.subheader("Confusion matrix")

    selected_model = st.radio(
        "Select classifier",
        ["gemini", "deepseek", "hybrid"],
        index=2,
        horizontal=True,
        format_func=str.title,
    )

    matrix = benchmark.get_confusion_matrix(
        selected_model
    )

    st.plotly_chart(
        confusion_matrix_chart(matrix),
        width="stretch",
    )

st.divider()

with st.container(border=True):
    st.subheader("Request latency")

    latency = benchmark.get_latency_metrics()

    latency_columns = [
        "average_ms",
        "median_ms",
        "p95_ms",
    ]

    latency_long = latency.melt(
        id_vars=["model"],
        value_vars=latency_columns,
        var_name="metric",
        value_name="milliseconds",
    )

    latency_long["seconds"] = (
        latency_long["milliseconds"] / 1000
    ).round(2)

    latency_long["metric"] = (
        latency_long["metric"].map({
            "average_ms": "Average",
            "median_ms": "Median",
            "p95_ms": "P95",
        })
    )

    st.plotly_chart(
        bar_chart(
            latency_long,
            x="metric",
            y="seconds",
            color="model",
        ),
        width="stretch",
    )

    st.dataframe(
        latency,
        width="stretch",
        hide_index=True,
    )

    st.caption(
        "Request durations include workflow overhead "
        "and failed requests, not only model inference."
    )

with st.container(border=True):
    st.subheader("Language performance")

    language = benchmark.get_language_performance()

    language_long = language.melt(
        id_vars=["language", "total"],
        value_vars=[
            "gemini_accuracy",
            "deepseek_accuracy",
            "hybrid_accuracy",
        ],
        var_name="model",
        value_name="accuracy",
    )

    language_long["model"] = (
        language_long["model"]
        .str.replace("_accuracy", "", regex=False)
    )

    st.plotly_chart(
        bar_chart(
            language_long,
            x="language",
            y="accuracy",
            color="model",
            percentage=True,
        ),
        width="stretch",
    )

st.divider()

st.subheader("Individual benchmark results")

results = benchmark.get_individual_results()

filter1, filter2, filter3 = st.columns(3)

with filter1:
    language_filter = st.selectbox(
        "Language",
        ["All", "EN", "DE"],
    )

with filter2:
    category_filter = st.selectbox(
        "Expected category",
        ["All"] + sorted(
            results["expected_category"].unique().tolist()
        ),
    )

with filter3:
    outcome_filter = st.selectbox(
        "Hybrid outcome",
        ["All", "Correct", "Incorrect"],
    )

filtered = results.copy()

if language_filter != "All":
    filtered = filtered[
        filtered["language"] == language_filter
    ]

if category_filter != "All":
    filtered = filtered[
        filtered["expected_category"] == category_filter
    ]

if outcome_filter == "Correct":
    filtered = filtered[
        filtered["hybrid_correct"]
    ]

elif outcome_filter == "Incorrect":
    filtered = filtered[
        ~filtered["hybrid_correct"]
    ]

display_columns = [
    "test_id",
    "language",
    "expected_category",
    "gemini_prediction",
    "deepseek_prediction",
    "hybrid_prediction",
    "hybrid_correct",
    "predicted_action",
    "adversarial",
]

st.caption(
    f"Showing {len(filtered)} of {len(results)} test cases"
)

st.dataframe(
    filtered[display_columns],
    width="stretch",
    hide_index=True,
)

st.download_button(
    "Download filtered results",
    data=filtered[display_columns].to_csv(index=False),
    file_name="hireflow_benchmark_results.csv",
    mime="text/csv",
    icon=":material/download:",
)

with st.expander("Evaluation limitations"):
    st.markdown(
        """
        - The dataset contains 50 synthetic emails.
        - Only six adversarial examples were evaluated.
        - Results represent a single benchmark run.
        - API availability affects measured accuracy.
        - Classification accuracy does not establish
          real-world security guarantees.
        - Production accuracy cannot be measured
          without independently labelled emails.
        """
    )
