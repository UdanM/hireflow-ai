
"""Regression tests for workflow sanitization.

All account identifiers and credentials used here are synthetic.
No private workflow exports are required.
"""

import copy
import io
import json
import tempfile
import unittest

from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from scripts import sanitize_workflows as sanitizer

from scripts.validate_workflows import (
    WORKFLOW_DIR,
    load_workflows,
    validate_workflows,
)


class SanitizerRegressionTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):

        cls.baseline = load_workflows(WORKFLOW_DIR)

    def setUp(self):

        self.temp_directory = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.temp_directory.cleanup
        )

        self.directory = Path(
            self.temp_directory.name
        )

        self.source = self.directory / "synthetic.json"

        self.output = self.directory / "sanitized"

        self.output.mkdir()

        self.workflows = copy.deepcopy(
            list(self.baseline.values())
        )

        self.id_mapping = {
            workflow["id"]: f"SyntheticPrivate{index:02}"
            for index, workflow in enumerate(
                self.workflows,
                start=1,
            )
        }

        self.create_synthetic_source()

    def create_synthetic_source(self):
        """Reintroduce synthetic account-specific settings."""

        label_mapping = {
            "CONFIGURE_GMAIL_REJECTION_LABEL_ID":
                "Label_" + "1001",

            "CONFIGURE_GMAIL_REVIEW_LABEL_ID":
                "Label_" + "1002",

            "CONFIGURE_GMAIL_OFFER_LABEL_ID":
                "Label_" + "1003",

            "CONFIGURE_GMAIL_INTERVIEW_LABEL_ID":
                "Label_" + "1004",
        }

        for workflow in self.workflows:

            workflow["id"] = self.id_mapping[
                workflow["id"]
            ]

            workflow["active"] = True

            workflow["pinData"] = {
                "Synthetic Sample": [
                    {"json": {"synthetic": True}}
                ]
            }

            settings = workflow.setdefault(
                "settings",
                {},
            )

            if settings.get("errorWorkflow"):

                settings["errorWorkflow"] = (
                    self.id_mapping[
                        settings["errorWorkflow"]
                    ]
                )

            for node in workflow["nodes"]:

                parameters = node["parameters"]

                if node["type"] == (
                    "n8n-nodes-base.executeWorkflow"
                ):

                    reference = parameters["workflowId"]

                    if isinstance(reference, dict):

                        reference["value"] = (
                            self.id_mapping[
                                reference["value"]
                            ]
                        )

                        reference["mode"] = "list"

                    else:

                        parameters["workflowId"] = (
                            self.id_mapping[reference]
                        )

                if node["type"] == (
                    "n8n-nodes-base.gmail"
                ):

                    labels = parameters.get("labelIds")

                    if isinstance(labels, list):

                        parameters["labelIds"] = [
                            label_mapping.get(label, label)
                            for label in labels
                        ]

                    elif isinstance(labels, str):

                        for public, private in (
                            label_mapping.items()
                        ):

                            labels = labels.replace(
                                public,
                                private,
                            )

                        parameters["labelIds"] = labels

                if node["type"] == (
                    "n8n-nodes-base.telegram"
                ):

                    parameters["chatId"] = "123456789"

                if node["type"] in (
                    "n8n-nodes-base.gmail",
                    "n8n-nodes-base.gmailTrigger",
                    "n8n-nodes-base.postgres",
                    "n8n-nodes-base.telegram",
                ):

                    node["credentials"] = {
                        "syntheticCredential": {
                            "id": "SyntheticCredentialID",
                            "name": "Synthetic Credential",
                        }
                    }

    def run_sanitizer(self):

        self.source.write_text(
            json.dumps(self.workflows),
            encoding="utf-8",
        )

        with (
            patch.object(
                sanitizer,
                "SOURCE",
                self.source,
            ),
            patch.object(
                sanitizer,
                "OUTPUT",
                self.output,
            ),
            redirect_stdout(io.StringIO()),
        ):

            sanitizer.main()

        return load_workflows(self.output)

    def test_sanitized_output_is_valid(self):

        result = self.run_sanitizer()

        summary = validate_workflows(
            result,
            verbose=False,
        )

        self.assertEqual(summary["workflows"], 7)

        self.assertEqual(summary["nodes"], 83)

    def test_credentials_and_pinned_data_removed(self):

        result = self.run_sanitizer()

        for workflow in result.values():

            self.assertFalse(workflow["active"])

            self.assertFalse(workflow.get("pinData"))

            for node in workflow["nodes"]:

                self.assertFalse(
                    node.get("credentials")
                )

    def test_workflow_connections_preserved(self):

        result = self.run_sanitizer()

        for filename, workflow in result.items():

            self.assertEqual(
                workflow["connections"],
                self.baseline[filename]["connections"],
            )

    def test_positive_label_branches_preserved(self):

        result = self.run_sanitizer()

        for filename in (
            "01_email_processing.json",
            "04_action_recovery.json",
        ):

            expected = next(
                node["parameters"]["labelIds"]
                for node in self.baseline[filename]["nodes"]
                if node["name"] == "Apply Positive Label"
            )

            actual = next(
                node["parameters"]["labelIds"]
                for node in result[filename]["nodes"]
                if node["name"] == "Apply Positive Label"
            )

            self.assertEqual(expected, actual)

    def test_code_and_sql_parameters_preserved(self):

        result = self.run_sanitizer()

        for filename, workflow in result.items():

            expected_nodes = {
                node["name"]: node
                for node in self.baseline[filename]["nodes"]
            }

            for node in workflow["nodes"]:

                if node["type"] in (
                    "n8n-nodes-base.code",
                    "n8n-nodes-base.postgres",
                    "n8n-nodes-base.httpRequest",
                ):

                    self.assertEqual(
                        node["parameters"],
                        expected_nodes[
                            node["name"]
                        ]["parameters"],
                        msg=(
                            f"{filename}/{node['name']}"
                        ),
                    )

    def test_public_workflow_ids_restored(self):

        result = self.run_sanitizer()

        for filename, workflow in result.items():

            self.assertEqual(
                workflow["id"],
                self.baseline[filename]["id"],
            )


if __name__ == "__main__":
    unittest.main()
