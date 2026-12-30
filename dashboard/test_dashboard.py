
from pathlib import Path

from streamlit.testing.v1 import AppTest


BASE_DIR = Path(__file__).resolve().parent


PAGES = [
    (
        "Overview",
        "pages/1_Overview.py",
        "Operational Overview",
    ),
    (
        "AI Performance",
        "pages/2_AI_Performance.py",
        "AI Performance",
    ),
    (
        "Security Analytics",
        "pages/3_Security_Analytics.py",
        "Security Analytics",
    ),
    (
        "System Health",
        "pages/4_System_Health.py",
        "System Health",
    ),
]


def assert_healthy(app, name):

    exceptions = [
        element.message
        for element in app.exception
    ]

    assert not exceptions, (
        f"{name}: {exceptions}"
    )

    errors = [
        element.value
        for element in app.error
    ]

    assert not errors, (
        f"{name}: {errors}"
    )


def test_page(name, path, expected_title):

    app = AppTest.from_file(
        str(BASE_DIR / path),
        default_timeout=60,
    )

    app.run()

    assert_healthy(app, name)

    titles = [
        element.value
        for element in app.title
    ]

    assert expected_title in titles, (
        f"Expected title missing: {expected_title}"
    )

    assert len(app.metric) > 0, (
        f"No metrics rendered on {name}"
    )

    print(
        f"{name}: PASS "
        f"({len(app.metric)} metrics rendered)"
    )

    return app


def test_ai_performance(app):

    metrics = {
        metric.label: metric.value
        for metric in app.metric
    }

    assert metrics["Gemini accuracy"] == "70.00%"
    assert metrics["Deepseek accuracy"] == "80.00%"
    assert metrics["Hybrid accuracy"] == "90.00%"

    outcome_filter = next(
        widget
        for widget in app.selectbox
        if widget.label == "Hybrid outcome"
    )

    outcome_filter.set_value("Incorrect").run()

    assert_healthy(app, "AI Performance filter")

    captions = [
        element.value
        for element in app.caption
    ]

    assert any(
        "Showing 5 of 50 test cases" in caption
        for caption in captions
    )

    print("AI benchmark filtering: PASS")


def test_security(app):

    metrics = {
        metric.label: metric.value
        for metric in app.metric
    }

    assert int(metrics["Adversarial emails"]) == 6

    assert (
        metrics["Injection detection rate"]
        == "66.67%"
    )

    assert int(
        metrics["Unsafe authorizations"]
    ) == 0

    detection_filter = next(
        widget
        for widget in app.selectbox
        if widget.label == "Detection outcome"
    )

    detection_filter.set_value("Missed").run()

    assert_healthy(app, "Security Analytics filter")

    captions = [
        element.value
        for element in app.caption
    ]

    assert any(
        "Showing 2 adversarial cases" in caption
        for caption in captions
    )

    print("Security benchmark filtering: PASS")


def main():

    print("\n=== DASHBOARD PAGE TESTS ===")

    applications = {}

    for name, path, title in PAGES:

        applications[name] = test_page(
            name, path, title
        )

    print("\n=== INTERACTION TESTS ===")

    test_ai_performance(
        applications["AI Performance"]
    )

    test_security(
        applications["Security Analytics"]
    )

    print("\nALL DASHBOARD TESTS PASSED")


if __name__ == "__main__":
    main()
