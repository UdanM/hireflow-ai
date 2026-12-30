
"""Unit and regression tests for public workflow validation."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from scripts.validate_workflows import (
    WORKFLOW_DIR,
    ValidationError,
    load_workflows,
    validate_workflows,
)


PRODUCTION = "01_email_processing.json"
CLASSIFIER = "02_production_classifier.json"
NOTIFICATION = "03_notification_service.json"
RECOVERY = "04_action_recovery.json"


class WorkflowValidationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Load the valid baseline once."""

        cls.baseline = load_workflows(WORKFLOW_DIR)

    def setUp(self):
        """Create an independent copy before every test."""

        self.workflows = copy.deepcopy(self.baseline)

    def get_node(self, filename, node_name):
        """Find a node by its workflow and name."""

        return next(
            node
            for node in self.workflows[filename]["nodes"]
            if node["name"] == node_name
        )

    def assert_invalid(self, message):
        """Verify that a specific validation rule rejects data."""

        with self.assertRaisesRegex(
            ValidationError,
            message,
        ):
            validate_workflows(
                self.workflows,
                verbose=False,
            )

    # ---------------------------------------------
    # Positive tests
    # ---------------------------------------------

    def test_valid_workflows(self):

        result = validate_workflows(
            self.workflows,
            verbose=False,
        )

        self.assertEqual(
            result,
            {
                "workflows": 7,
                "nodes": 83,
                "subworkflow_calls": 4,
                "error_handlers": 3,
                "static_labels": 4,
                "dynamic_labels": 2,
                "telegram_nodes": 3,
            },
        )

    def test_validation_does_not_modify_input(self):

        before = copy.deepcopy(self.workflows)

        validate_workflows(
            self.workflows,
            verbose=False,
        )

        self.assertEqual(before, self.workflows)

    # ---------------------------------------------
    # Workflow identity and structure
    # ---------------------------------------------

    def test_missing_workflow(self):

        del self.workflows[CLASSIFIER]

        self.assert_invalid(
            "Unexpected workflow collection"
        )

    def test_unexpected_workflow(self):

        self.workflows["unexpected.json"] = {}

        self.assert_invalid(
            "Unexpected workflow collection"
        )

    def test_incorrect_workflow_name(self):

        self.workflows[PRODUCTION]["name"] = "Wrong name"

        self.assert_invalid(
            "Unexpected workflow name"
        )

    def test_incorrect_workflow_id(self):

        self.workflows[PRODUCTION]["id"] = "WrongID"

        self.assert_invalid(
            "Unexpected workflow ID"
        )

    def test_active_workflow(self):

        self.workflows[PRODUCTION]["active"] = True

        self.assert_invalid(
            "Workflow must be inactive"
        )

    def test_pinned_execution_data(self):

        self.workflows[CLASSIFIER]["pinData"] = {
            "Example": [{"json": {"synthetic": True}}]
        }

        self.assert_invalid(
            "Pinned execution data found"
        )

    def test_missing_node(self):

        self.workflows[PRODUCTION]["nodes"].pop()

        self.assert_invalid(
            "Unexpected node count"
        )

    def test_duplicate_node_name(self):

        nodes = self.workflows[PRODUCTION]["nodes"]

        nodes[1]["name"] = nodes[0]["name"]

        self.assert_invalid(
            "Duplicate node name"
        )

    def test_duplicate_node_id(self):

        nodes = self.workflows[PRODUCTION]["nodes"]

        nodes[1]["id"] = nodes[0]["id"]

        self.assert_invalid(
            "Duplicate node ID"
        )

    def test_invalid_node_parameters(self):

        node = self.workflows[PRODUCTION]["nodes"][0]

        node["parameters"] = []

        self.assert_invalid(
            "Invalid node parameters"
        )

    # ---------------------------------------------
    # Connections and dependencies
    # ---------------------------------------------

    def test_unknown_connection_source(self):

        connections = (
            self.workflows[PRODUCTION]["connections"]
        )

        connections["Nonexistent Node"] = {
            "main": []
        }

        self.assert_invalid(
            "Unknown connection source"
        )

    def test_unknown_connection_destination(self):

        connections = (
            self.workflows[PRODUCTION]["connections"]
        )

        connection = next(
            connection
            for connection_types in connections.values()
            for outputs in connection_types.values()
            for output in outputs
            for connection in output
        )

        connection["node"] = "Nonexistent Node"

        self.assert_invalid(
            "Unknown connection destination"
        )

    def test_invalid_connection_index(self):

        connections = (
            self.workflows[PRODUCTION]["connections"]
        )

        connection = next(
            connection
            for connection_types in connections.values()
            for outputs in connection_types.values()
            for output in outputs
            for connection in output
        )

        connection["index"] = -1

        self.assert_invalid(
            "Invalid connection index"
        )

    def test_wrong_subworkflow_destination(self):

        node = self.get_node(
            PRODUCTION,
            "Run Hybrid Classifier",
        )

        node["parameters"]["workflowId"] = {
            "__rl": True,
            "value": "HireFlowPublic03",
            "mode": "id",
        }

        self.assert_invalid(
            "Incorrect subworkflow destination"
        )

    def test_missing_subworkflow_destination(self):

        node = self.get_node(
            PRODUCTION,
            "Run Hybrid Classifier",
        )

        del node["parameters"]["workflowId"]

        self.assert_invalid(
            "Incorrect subworkflow destination"
        )

    def test_wrong_subworkflow_reference_mode(self):

        node = self.get_node(
            PRODUCTION,
            "Run Hybrid Classifier",
        )

        node["parameters"]["workflowId"] = {
            "__rl": True,
            "value": "HireFlowPublic02",
            "mode": "list",
        }

        self.assert_invalid(
            "Subworkflow must use ID mode"
        )

    def test_incorrect_error_handler(self):

        self.workflows[PRODUCTION]["settings"][
            "errorWorkflow"
        ] = "HireFlowPublic03"

        self.assert_invalid(
            "Incorrect error handler"
        )

    def test_missing_error_handler(self):

        del self.workflows[PRODUCTION]["settings"][
            "errorWorkflow"
        ]

        self.assert_invalid(
            "Incorrect error handler"
        )

    # ---------------------------------------------
    # Privacy and security
    # ---------------------------------------------

    def test_credential_binding(self):

        node = self.workflows[PRODUCTION]["nodes"][0]

        node["credentials"] = {
            "gmailOAuth2": {
                "id": "synthetic-id",
                "name": "Synthetic credential",
            }
        }

        self.assert_invalid(
            "Credential binding found"
        )

    def test_embedded_google_api_key(self):

        node = self.workflows[CLASSIFIER]["nodes"][0]

        # Construct a fake key without embedding a complete
        # credential-shaped string in the source file.

        node["parameters"]["syntheticSecret"] = (
            "AIza" + "A" * 35
        )

        self.assert_invalid(
            "Potential secret detected.*Google API key"
        )

    def test_embedded_telegram_token(self):

        node = self.workflows[NOTIFICATION]["nodes"][0]

        node["parameters"]["syntheticSecret"] = (
            "123456789" + ":" + "A" * 35
        )

        self.assert_invalid(
            "Potential secret detected.*Telegram bot token"
        )

    def test_private_gmail_label_id(self):

        node = self.get_node(
            PRODUCTION,
            "Apply Rejection Label",
        )

        node["parameters"]["labelIds"] = [
            "Label_" + "123456789"
        ]

        self.assert_invalid(
            "Potential secret detected.*Private Gmail label ID"
        )

    # ---------------------------------------------
    # Gmail label regression tests
    # ---------------------------------------------

    def test_wrong_static_label(self):

        node = self.get_node(
            PRODUCTION,
            "Apply Rejection Label",
        )

        node["parameters"]["labelIds"] = [
            "CONFIGURE_GMAIL_REVIEW_LABEL_ID"
        ]

        self.assert_invalid(
            "Incorrect static Gmail label"
        )

    def test_reversed_positive_label_branches(self):

        node = self.get_node(
            PRODUCTION,
            "Apply Positive Label",
        )

        node["parameters"]["labelIds"] = (
            '={{ ['
            '$json.details.category === "JOB_OFFER"'
            ' ? "CONFIGURE_GMAIL_INTERVIEW_LABEL_ID"'
            ' : "CONFIGURE_GMAIL_OFFER_LABEL_ID"'
            '] }}'
        )

        self.assert_invalid(
            "Incorrect positive label expression"
        )

    def test_identical_positive_label_branches(self):

        node = self.get_node(
            RECOVERY,
            "Apply Positive Label",
        )

        node["parameters"]["labelIds"] = (
            '={{ ['
            '$json.details.category === "JOB_OFFER"'
            ' ? "CONFIGURE_GMAIL_OFFER_LABEL_ID"'
            ' : "CONFIGURE_GMAIL_OFFER_LABEL_ID"'
            '] }}'
        )

        self.assert_invalid(
            "Incorrect positive label expression"
        )

    def test_wrong_positive_label_condition(self):

        node = self.get_node(
            PRODUCTION,
            "Apply Positive Label",
        )

        expression = node["parameters"]["labelIds"]

        node["parameters"]["labelIds"] = (
            expression.replace(
                '"JOB_OFFER"',
                '"REJECTION"',
            )
        )

        self.assert_invalid(
            "Incorrect positive label expression"
        )

    def test_missing_dynamic_label(self):

        node = self.get_node(
            PRODUCTION,
            "Apply Positive Label",
        )

        del node["parameters"]["labelIds"]

        self.assert_invalid(
            "Missing dynamic Gmail labels"
        )

    # ---------------------------------------------
    # Telegram and caller permissions
    # ---------------------------------------------

    def test_private_telegram_chat_id(self):

        node = next(
            node
            for node in self.workflows[NOTIFICATION]["nodes"]
            if node["type"] == "n8n-nodes-base.telegram"
        )

        node["parameters"]["chatId"] = "123456789"

        self.assert_invalid(
            "Invalid Telegram chat placeholder"
        )

    def test_empty_restricted_caller_list(self):

        settings = self.workflows[CLASSIFIER].setdefault(
            "settings",
            {},
        )

        settings["callerPolicy"] = "workflowsFromAList"

        settings["callerIds"] = ""

        self.assert_invalid(
            "Restricted caller policy has no allowed callers"
        )

    def test_unresolved_caller_id(self):

        settings = self.workflows[CLASSIFIER].setdefault(
            "settings",
            {},
        )

        settings["callerPolicy"] = "workflowsFromAList"

        settings["callerIds"] = "UnknownWorkflowID"

        self.assert_invalid(
            "Unresolved caller ID"
        )

    def test_required_caller_not_permitted(self):

        settings = self.workflows[CLASSIFIER].setdefault(
            "settings",
            {},
        )

        settings["callerPolicy"] = "workflowsFromAList"

        settings["callerIds"] = "HireFlowPublic01"

        self.assert_invalid(
            "Required caller is not permitted"
        )

    def test_valid_restricted_caller_list(self):

        settings = self.workflows[CLASSIFIER].setdefault(
            "settings",
            {},
        )

        settings["callerPolicy"] = "workflowsFromAList"

        settings["callerIds"] = (
            "HireFlowPublic01,HireFlowPublic07"
        )

        result = validate_workflows(
            self.workflows,
            verbose=False,
        )

        self.assertEqual(result["workflows"], 7)


class WorkflowLoadingTests(unittest.TestCase):

    def setUp(self):

        self.temp_directory = tempfile.TemporaryDirectory()

        self.addCleanup(
            self.temp_directory.cleanup
        )

        self.directory = Path(
            self.temp_directory.name
        )

        for source in WORKFLOW_DIR.glob("*.json"):

            destination = self.directory / source.name

            destination.write_bytes(
                source.read_bytes()
            )

    def test_load_valid_files(self):

        workflows = load_workflows(self.directory)

        self.assertEqual(len(workflows), 7)

    def test_missing_json_file(self):

        (self.directory / CLASSIFIER).unlink()

        with self.assertRaisesRegex(
            ValidationError,
            "Workflow inventory mismatch",
        ):
            load_workflows(self.directory)

    def test_unexpected_json_file(self):

        (self.directory / "unexpected.json").write_text(
            "{}",
            encoding="utf-8",
        )

        with self.assertRaisesRegex(
            ValidationError,
            "Workflow inventory mismatch",
        ):
            load_workflows(self.directory)

    def test_invalid_json_syntax(self):

        (self.directory / PRODUCTION).write_text(
            '{"invalid":',
            encoding="utf-8",
        )

        with self.assertRaisesRegex(
            ValidationError,
            "Invalid JSON",
        ):
            load_workflows(self.directory)

    def test_invalid_json_object_type(self):

        (self.directory / PRODUCTION).write_text(
            json.dumps([]),
            encoding="utf-8",
        )

        with self.assertRaisesRegex(
            ValidationError,
            "Expected a JSON object",
        ):
            load_workflows(self.directory)


if __name__ == "__main__":
    unittest.main()
