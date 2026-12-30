
"""Validate public HireFlow workflow definitions.

This module performs read-only validation without requiring
n8n, Docker, external credentials or private workflow exports.
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / "workflows"

EXPECTED_WORKFLOWS = {
    "01_email_processing.json": (
        "HireFlow AI - Production",
        "HireFlowPublic01",
        45,
    ),
    "02_production_classifier.json": (
        "HireFlow AI - Production Classifier",
        "HireFlowPublic02",
        9,
    ),
    "03_notification_service.json": (
        "HireFlow AI - Notification Service",
        "HireFlowPublic03",
        3,
    ),
    "04_action_recovery.json": (
        "HireFlow AI - Action Recovery",
        "HireFlowPublic04",
        9,
    ),
    "05_action_monitoring.json": (
        "HireFlow AI - Action Monitoring",
        "HireFlowPublic05",
        6,
    ),
    "06_error_handler.json": (
        "HireFlow AI - Error Handler",
        "HireFlowPublic06",
        3,
    ),
    "07_final_benchmark.json": (
        "HireFlow AI - Final Benchmark",
        "HireFlowPublic07",
        8,
    ),
}

EXPECTED_SUBWORKFLOWS = {
    ("HireFlowPublic01", "Run Hybrid Classifier"):
        "HireFlowPublic02",

    ("HireFlowPublic01", "Send Recruitment Notification"):
        "HireFlowPublic03",

    ("HireFlowPublic01", "Send Review Notification"):
        "HireFlowPublic03",

    ("HireFlowPublic07", "Run Production Classifier"):
        "HireFlowPublic02",
}

EXPECTED_ERROR_HANDLERS = {
    "HireFlowPublic01": "HireFlowPublic06",
    "HireFlowPublic04": "HireFlowPublic06",
    "HireFlowPublic05": "HireFlowPublic06",
}

EXPECTED_STATIC_LABELS = {
    ("HireFlowPublic01", "Apply Rejection Label"):
        "CONFIGURE_GMAIL_REJECTION_LABEL_ID",

    ("HireFlowPublic01", "Apply Manual Review Label"):
        "CONFIGURE_GMAIL_REVIEW_LABEL_ID",

    ("HireFlowPublic04", "Retry Rejection Label"):
        "CONFIGURE_GMAIL_REJECTION_LABEL_ID",

    ("HireFlowPublic04", "Retry Manual Review Label"):
        "CONFIGURE_GMAIL_REVIEW_LABEL_ID",
}

EXPECTED_DYNAMIC_LABELS = {
    ("HireFlowPublic01", "Apply Positive Label"),
    ("HireFlowPublic04", "Apply Positive Label"),
}

POSITIVE_LABEL_PATTERN = re.compile(
    r'=\{\{\s*\[\s*'
    r'\$json\.details\.category\s*===\s*"JOB_OFFER"\s*'
    r'\?\s*"CONFIGURE_GMAIL_OFFER_LABEL_ID"\s*'
    r':\s*"CONFIGURE_GMAIL_INTERVIEW_LABEL_ID"\s*'
    r'\]\s*\}\}\s*'
)

SECRET_PATTERNS = {
    "Google API key":
        r"AIza[0-9A-Za-z_-]{30,}",

    "Telegram bot token":
        r"\b[0-9]{6,12}:[0-9A-Za-z_-]{30,}\b",

    "Private key":
        r"-----BEGIN [A-Z ]*PRIVATE KEY-----",

    "GitHub classic token":
        r"ghp_[0-9A-Za-z]{30,}",

    "GitHub fine-grained token":
        r"github_pat_[0-9A-Za-z_]{20,}",

    "Google OAuth client secret":
        r"GOCSPX-[0-9A-Za-z_-]+",

    "Google access token":
        r"ya29\.[0-9A-Za-z_-]+",

    "Google OAuth client ID":
        r"[0-9]+-[0-9A-Za-z_-]+"
        r"\.apps\.googleusercontent\.com",

    "Private Gmail label ID":
        r"Label_[0-9]+",

    "Bearer token":
        r"Bearer\s+[0-9A-Za-z._-]{30,}",
}

class ValidationError(Exception):
    """Raised when a workflow violates a validation rule."""

def require(condition, message):
    """Raise a descriptive error when a rule fails."""

    if not condition:
        raise ValidationError(message)

def load_workflows(directory):
    """Load the expected workflow files."""

    require(
        directory.is_dir(),
        f"Workflow directory not found: {directory}",
    )

    actual_files = {
        path.name
        for path in directory.glob("*.json")
    }

    expected_files = set(EXPECTED_WORKFLOWS)

    require(
        actual_files == expected_files,
        "Workflow inventory mismatch. "
        f"Missing: {sorted(expected_files - actual_files)}; "
        f"Unexpected: {sorted(actual_files - expected_files)}",
    )

    workflows = {}

    for filename in sorted(expected_files):

        path = directory / filename

        try:
            data = json.loads(
                path.read_text(encoding="utf-8")
            )

        except json.JSONDecodeError as error:
            raise ValidationError(
                f"Invalid JSON: {filename}: {error}"
            ) from error

        require(
            isinstance(data, dict),
            f"Expected a JSON object: {filename}",
        )

        workflows[filename] = data

    return workflows

def scan_for_secrets(workflow, context):
    """Reject recognized secret patterns.

    Secret values are deliberately excluded from error messages.
    """

    serialized = json.dumps(
        workflow,
        ensure_ascii=False,
    )

    for description, pattern in SECRET_PATTERNS.items():

        require(
            re.search(pattern, serialized) is None,
            f"Potential secret detected: "
            f"{context}: {description}",
        )

def validate_workflow_identity(filename, workflow):
    """Check workflow metadata and expected node count."""

    expected_name, expected_id, expected_count = (
        EXPECTED_WORKFLOWS[filename]
    )

    require(
        workflow.get("name") == expected_name,
        f"Unexpected workflow name: {filename}",
    )

    require(
        workflow.get("id") == expected_id,
        f"Unexpected workflow ID: {filename}",
    )

    require(
        workflow.get("active") is False,
        f"Workflow must be inactive: {filename}",
    )

    require(
        not workflow.get("pinData"),
        f"Pinned execution data found: {filename}",
    )

    nodes = workflow.get("nodes")

    require(
        isinstance(nodes, list),
        f"Invalid node collection: {filename}",
    )

    require(
        len(nodes) == expected_count,
        f"Unexpected node count: {filename}",
    )

def validate_nodes(workflow):
    """Validate node identities and basic configuration."""

    workflow_name = workflow["name"]

    node_names = set()
    node_ids = set()

    for node in workflow["nodes"]:

        require(
            isinstance(node, dict),
            f"Invalid node object: {workflow_name}",
        )

        name = node.get("name")
        node_id = node.get("id")
        node_type = node.get("type")

        require(
            isinstance(name, str) and bool(name),
            f"Missing node name: {workflow_name}",
        )

        context = f"{workflow_name}/{name}"

        require(
            name not in node_names,
            f"Duplicate node name: {context}",
        )

        require(
            isinstance(node_id, str) and bool(node_id),
            f"Missing node ID: {context}",
        )

        require(
            node_id not in node_ids,
            f"Duplicate node ID: {context}",
        )

        require(
            isinstance(node_type, str) and bool(node_type),
            f"Missing node type: {context}",
        )

        require(
            isinstance(node.get("parameters"), dict),
            f"Invalid node parameters: {context}",
        )

        require(
            "typeVersion" in node,
            f"Missing node type version: {context}",
        )

        require(
            not node.get("credentials"),
            f"Credential binding found: {context}",
        )

        node_names.add(name)
        node_ids.add(node_id)

    return node_names

def validate_connections(workflow, node_names):
    """Ensure every connection references an existing node."""

    workflow_name = workflow["name"]
    connections = workflow.get("connections")

    require(
        isinstance(connections, dict),
        f"Invalid connections: {workflow_name}",
    )

    for source, connection_types in connections.items():

        require(
            source in node_names,
            f"Unknown connection source: "
            f"{workflow_name}/{source}",
        )

        require(
            isinstance(connection_types, dict),
            f"Invalid connection structure: {source}",
        )

        for outputs in connection_types.values():

            require(
                isinstance(outputs, list),
                f"Invalid connection outputs: {source}",
            )

            for output in outputs:

                require(
                    isinstance(output, list),
                    f"Invalid output structure: {source}",
                )

                for connection in output:

                    require(
                        isinstance(connection, dict),
                        f"Invalid connection: {source}",
                    )

                    target = connection.get("node")

                    require(
                        target in node_names,
                        f"Unknown connection destination: "
                        f"{workflow_name}/{source} -> {target}",
                    )

                    index = connection.get("index")

                    require(
                        type(index) is int and index >= 0,
                        f"Invalid connection index: "
                        f"{source} -> {target}",
                    )

def validate_subworkflows(workflow):
    """Validate exact subworkflow destinations."""

    workflow_id = workflow["id"]
    found = {}

    for node in workflow["nodes"]:

        if node["type"] != "n8n-nodes-base.executeWorkflow":
            continue

        key = (workflow_id, node["name"])

        require(
            key in EXPECTED_SUBWORKFLOWS,
            f"Unexpected subworkflow call: {key}",
        )

        reference = node["parameters"].get("workflowId")

        if isinstance(reference, dict):

            require(
                reference.get("mode") == "id",
                f"Subworkflow must use ID mode: {key}",
            )

            reference = reference.get("value")

        expected = EXPECTED_SUBWORKFLOWS[key]

        require(
            reference == expected,
            f"Incorrect subworkflow destination: {key}",
        )

        found[key] = reference

    return found

def validate_error_handler(workflow):
    """Check error handler configuration."""

    workflow_id = workflow["id"]
    settings = workflow.get("settings") or {}

    require(
        isinstance(settings, dict),
        f"Invalid workflow settings: {workflow_id}",
    )

    actual = settings.get("errorWorkflow") or None
    expected = EXPECTED_ERROR_HANDLERS.get(workflow_id)

    require(
        actual == expected,
        f"Incorrect error handler: {workflow_id}",
    )

    return int(expected is not None)

def validate_gmail_labels(workflow):
    """Validate static and conditional Gmail labels."""

    workflow_id = workflow["id"]

    static_found = set()
    dynamic_found = set()

    for node in workflow["nodes"]:

        if node["type"] != "n8n-nodes-base.gmail":
            continue

        parameters = node["parameters"]
        key = (workflow_id, node["name"])

        if "labelIds" not in parameters:
            continue

        labels = parameters["labelIds"]

        if key in EXPECTED_STATIC_LABELS:

            require(
                labels == [EXPECTED_STATIC_LABELS[key]],
                f"Incorrect static Gmail label: {key}",
            )

            static_found.add(key)

        elif key in EXPECTED_DYNAMIC_LABELS:

            require(
                isinstance(labels, str),
                f"Invalid dynamic label type: {key}",
            )

            require(
                POSITIVE_LABEL_PATTERN.fullmatch(labels)
                is not None,
                f"Incorrect positive label expression: {key}",
            )

            dynamic_found.add(key)

        else:
            raise ValidationError(
                f"Unexpected Gmail label configuration: {key}"
            )

    return static_found, dynamic_found

def validate_telegram(workflow):
    """Check that Telegram destinations are placeholders."""

    count = 0

    for node in workflow["nodes"]:

        if node["type"] != "n8n-nodes-base.telegram":
            continue

        chat_id = node["parameters"].get("chatId")

        require(
            isinstance(chat_id, str)
            and re.fullmatch(
                r"CONFIGURE_[A-Z0-9_]*CHAT_ID",
                chat_id,
            ) is not None,
            f"Invalid Telegram chat placeholder: "
            f"{workflow['name']}/{node['name']}",
        )

        count += 1

    return count

def validate_caller_policy(workflow):
    """Reject empty or unresolved restricted caller lists."""

    settings = workflow.get("settings") or {}

    if settings.get("callerPolicy") != "workflowsFromAList":
        return

    caller_ids = settings.get("callerIds")

    if isinstance(caller_ids, str):
        caller_ids = [
            value.strip()
            for value in caller_ids.split(",")
            if value.strip()
        ]

    require(
        isinstance(caller_ids, list) and bool(caller_ids),
        f"Restricted caller policy has no allowed callers: "
        f"{workflow['name']}",
    )

    public_ids = {
        metadata[1]
        for metadata in EXPECTED_WORKFLOWS.values()
    }

    require(
        all(
            isinstance(caller_id, str)
            and caller_id in public_ids
            for caller_id in caller_ids
        ),
        f"Unresolved caller ID: {workflow['name']}",
    )

    required_callers = {
        caller_id
        for (caller_id, _), target_id
        in EXPECTED_SUBWORKFLOWS.items()
        if target_id == workflow["id"]
    }

    require(
        required_callers.issubset(set(caller_ids)),
        f"Required caller is not permitted: "
        f"{workflow['name']}",
    )

def validate_workflows(workflows, verbose=True):
    """Run all validation rules against the public workflows."""

    require(
        set(workflows) == set(EXPECTED_WORKFLOWS),
        "Unexpected workflow collection",
    )

    total_nodes = 0
    subworkflow_calls = {}
    error_handlers = 0
    static_labels = set()
    dynamic_labels = set()
    telegram_nodes = 0

    for filename, workflow in workflows.items():

        validate_workflow_identity(filename, workflow)

        scan_for_secrets(workflow, filename)

        node_names = validate_nodes(workflow)

        validate_connections(workflow, node_names)

        subworkflow_calls.update(
            validate_subworkflows(workflow)
        )

        error_handlers += validate_error_handler(workflow)

        static, dynamic = validate_gmail_labels(workflow)

        static_labels.update(static)
        dynamic_labels.update(dynamic)

        telegram_nodes += validate_telegram(workflow)

        validate_caller_policy(workflow)

        total_nodes += len(node_names)

        if verbose:
            print(
                f"PASS: {workflow['name']} "
                f"({len(node_names)} nodes)"
            )

    require(
        total_nodes == 83,
        "Expected 83 nodes",
    )

    require(
        subworkflow_calls == EXPECTED_SUBWORKFLOWS,
        "Missing or incorrect subworkflow calls",
    )

    require(
        error_handlers == 3,
        "Expected three error handler references",
    )

    require(
        static_labels == set(EXPECTED_STATIC_LABELS),
        "Missing static Gmail labels",
    )

    require(
        dynamic_labels == EXPECTED_DYNAMIC_LABELS,
        "Missing dynamic Gmail labels",
    )

    require(
        telegram_nodes == 3,
        "Expected three Telegram nodes",
    )

    return {
        "workflows": len(workflows),
        "nodes": total_nodes,
        "subworkflow_calls": len(subworkflow_calls),
        "error_handlers": error_handlers,
        "static_labels": len(static_labels),
        "dynamic_labels": len(dynamic_labels),
        "telegram_nodes": telegram_nodes,
    }

def main():

    parser = argparse.ArgumentParser(
        description="Validate public HireFlow workflows"
    )

    parser.add_argument(
        "--directory",
        type=Path,
        default=WORKFLOW_DIR,
        help="Directory containing workflow JSON files",
    )

    args = parser.parse_args()

    try:

        workflows = load_workflows(args.directory)

        results = validate_workflows(workflows)

    except (ValidationError, OSError) as error:

        print(
            f"VALIDATION FAILED: {error}",
            file=sys.stderr,
        )

        return 1

    print("\n=== VALIDATION SUMMARY ===")

    for key, value in results.items():
        print(f"{key}: {value}")

    print("\nALL WORKFLOW VALIDATION CHECKS PASSED")

    return 0

if __name__ == "__main__":
    sys.exit(main())
