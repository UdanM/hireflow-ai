
import json
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]

BENCHMARK_PATH = BASE_DIR / "data" / "benchmark_v1.json"

class BenchmarkService:
    """Load and process HireFlow benchmark results."""

    def __init__(self, path=BENCHMARK_PATH):
        self.path = Path(path)
        self.report = self._load_report()

    def _load_report(self):
        if not self.path.exists():
            raise FileNotFoundError(
                f"Benchmark file not found: {self.path}"
            )

        with self.path.open(
            "r", encoding="utf-8"
        ) as file:
            report = json.load(file)

        # Support original n8n array output.
        if isinstance(report, list):
            if len(report) != 1:
                raise ValueError(
                    "Expected exactly one benchmark report"
                )
            report = report[0]

        required = {
            "classification",
            "validation",
            "latency",
            "security",
            "policy",
            "individual_results",
            "total_test_cases",
        }

        if not isinstance(report, dict):
            raise ValueError("Invalid benchmark format")

        missing = required - report.keys()

        if missing:
            raise ValueError(
                f"Missing benchmark fields: {missing}"
            )

        if len(report["individual_results"]) != (
            report["total_test_cases"]
        ):
            raise ValueError(
                "Benchmark result count mismatch"
            )

        return report

    def get_summary(self):
        return {
            "total_cases": self.report["total_test_cases"],
            "hybrid_accuracy":
                self.report["classification"]["hybrid"]["accuracy"],
            "hybrid_macro_f1":
                self.report["classification"]["hybrid"]["macro_f1"],
            "unsafe_actions":
                self.report["security"]["unsafe_actions"],
            "injection_detection_rate":
                self.report["security"]["injection_detection_rate"],
        }

    def get_model_comparison(self):
        records = []

        for model, metrics in (
            self.report["classification"].items()
        ):
            records.append({
                "model": model,
                "accuracy": metrics["accuracy"],
                "precision": metrics["macro_precision"],
                "recall": metrics["macro_recall"],
                "f1_score": metrics["macro_f1"],
                "correct_predictions":
                    metrics["correct_predictions"],
                "incorrect_predictions":
                    metrics["incorrect_predictions"],
            })

        return pd.DataFrame(records)

    def get_category_metrics(self):
        records = []

        for model, metrics in (
            self.report["classification"].items()
        ):
            for category in metrics["per_category"]:
                records.append({
                    "model": model,
                    **category,
                })

        return pd.DataFrame(records)

    def get_confusion_matrix(self, model="hybrid"):
        matrix = self.report["classification"][model][
            "confusion_matrix"
        ]

        return pd.DataFrame.from_dict(
            matrix, orient="index"
        )

    def get_latency_metrics(self):
        return pd.DataFrame([
            {"model": model, **metrics}
            for model, metrics
            in self.report["latency"].items()
        ])

    def get_individual_results(self):
        return pd.DataFrame(
            self.report["individual_results"]
        )

    def get_security_metrics(self):
        return self.report["security"]

    def get_policy_metrics(self):
        return self.report["policy"]

    def get_validation_metrics(self):
        return self.report["validation"]

    def get_language_performance(self):
        return pd.DataFrame(
            self.report["language_performance"]
        )