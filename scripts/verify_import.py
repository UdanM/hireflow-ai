
"""Verify that n8n preserves portable workflow definitions."""

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / "workflows"


EXPECTED_NODE_COUNTS = {
    "HireFlow AI - Production": 45,
    "HireFlow AI - Production Classifier": 9,
    "HireFlow AI - Notification Service": 3,
    "HireFlow AI - Action Recovery": 9,
    "HireFlow AI - Action Monitoring": 6,
    "HireFlow AI - Error Handler": 3,
    "HireFlow AI - Final Benchmark": 8,
}


def require(condition, message):
    """Stop verification when an expected condition fails."""

    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def index_workflows(workflows):
    """Index workflows by name and reject duplicates."""

    indexed = {}

    for workflow in workflows:
        name = workflow["name"]

        require(
            name not in indexed,
            f"Duplicate workflow: {name}",
        )

        indexed[name] = workflow

    return indexed


def load_expected():
    """Load the public workflow definitions."""

    workflows = [
        read_json(path)
        for path in sorted(WORKFLOW_DIR.glob("*.json"))
    ]

    return index_workflows(workflows)


def load_imported(path):
    """Load the n8n round-trip export."""

    data = read_json(path)

    if isinstance(data, dict):
        data = [data]

    require(
        isinstance(data, list),
        "Unexpected export format",
    )

    return index_workflows(data)


def index_nodes(nodes):
    """Index nodes by name and reject duplicates."""

    indexed = {}

    for node in nodes:
        name = node["name"]

        require(
            name not in indexed,
            f"Duplicate node: {name}",
        )

        indexed[name] = node

    return indexed


def compare_nodes(expected, actual, context):
    """Verify node configuration and execution behaviour."""

    fields = (
        "id",
        "type",
        "typeVersion",
        "parameters",
        "disabled",
        "onError",
        "continueOnFail",
        "retryOnFail",
        "maxTries",
        "waitBetweenTries",
        "alwaysOutputData",
        "executeOnce",
    )

    defaults = {
        "disabled": False,
        "continueOnFail": False,
        "retryOnFail": False,
        "alwaysOutputData": False,
        "executeOnce": False,
        "onError": "stopWorkflow",
    }

    for field in fields:

        default = defaults.get(field)

        require(
            expected.get(field, default)
            == actual.get(field, default),
            f"Node field changed: {context}/{field}",
        )

    require(
        not actual.get("credentials"),
        f"Unexpected credentials: {context}",
    )


def verify(expected, imported):
    """Verify workflow identity, structure and dependencies."""

    require(
        set(expected) == set(EXPECTED_NODE_COUNTS),
        "Unexpected public workflow collection",
    )

    require(
        set(expected) == set(imported),
        "Imported workflow collection differs",
    )

    ids = {
        workflow["id"]
        for workflow in imported.values()
    }

    require(
        len(ids) == 7,
        "Duplicate or missing workflow IDs",
    )

    total_nodes = 0
    subworkflow_calls = 0
    error_references = 0
    dynamic_labels = 0

    for name, original in expected.items():

        actual = imported[name]

        require(
            original["id"] == actual["id"],
            f"Workflow ID changed: {name}",
        )

        require(
            actual.get("active") is False,
            f"Workflow is active: {name}",
        )

        require(
            not actual.get("pinData"),
            f"Pinned data found: {name}",
        )

        original_nodes = index_nodes(
            original["nodes"]
        )

        actual_nodes = index_nodes(
            actual["nodes"]
        )

        require(
            set(original_nodes) == set(actual_nodes),
            f"Node collection changed: {name}",
        )

        require(
            len(actual_nodes) == EXPECTED_NODE_COUNTS[name],
            f"Unexpected node count: {name}",
        )

        require(
            original["connections"] == actual["connections"],
            f"Connections changed: {name}",
        )

        total_nodes += len(actual_nodes)

        for node_name, node in actual_nodes.items():

            context = f"{name}/{node_name}"

            compare_nodes(
                original_nodes[node_name],
                node,
                context,
            )

            if node["type"] == "n8n-nodes-base.executeWorkflow":

                reference = node["parameters"]["workflowId"]

                if isinstance(reference, dict):
                    reference = reference["value"]

                require(
                    reference in ids,
                    f"Unresolved dependency: {context}",
                )

                subworkflow_calls += 1

            if (
                node["type"] == "n8n-nodes-base.gmail"
                and node_name == "Apply Positive Label"
            ):

                expression = node["parameters"]["labelIds"]

                require(
                    "CONFIGURE_GMAIL_OFFER_LABEL_ID"
                    in expression,
                    f"Missing offer label: {context}",
                )

                require(
                    "CONFIGURE_GMAIL_INTERVIEW_LABEL_ID"
                    in expression,
                    f"Missing interview label: {context}",
                )

                dynamic_labels += 1

        original_settings = original.get("settings") or {}
        actual_settings = actual.get("settings") or {}

        # Preserve explicitly configured workflow settings.
        for key, value in original_settings.items():

            require(
                actual_settings.get(key) == value,
                f"Workflow setting changed: {name}/{key}",
            )

        actual_error = actual_settings.get("errorWorkflow")

        if actual_error:

            require(
                actual_error in ids,
                f"Unresolved error handler: {name}",
            )

            error_references += 1

        print(
            f"PASS: {name} "
            f"({len(actual_nodes)} nodes)"
        )

    require(total_nodes == 83, "Expected 83 nodes")

    require(
        subworkflow_calls == 4,
        "Expected four subworkflow calls",
    )

    require(
        error_references == 3,
        "Expected three error handler references",
    )

    require(
        dynamic_labels == 2,
        "Expected two dynamic label expressions",
    )

    print("\n=== IMPORT VERIFICATION ===")
    print("Workflows:", len(imported))
    print("Nodes:", total_nodes)
    print("Subworkflow references:", subworkflow_calls)
    print("Error handler references:", error_references)
    print("Dynamic positive label expressions:", dynamic_labels)
    print("Workflow IDs preserved: YES")
    print("Node parameters preserved: YES")
    print("Node execution settings preserved: YES")
    print("Connections preserved: YES")
    print("Explicit workflow settings preserved: YES")
    print("Active workflows: 0")
    print("Credential bindings: 0")

    print("\nALL IMPORT VERIFICATION CHECKS PASSED")


def main():

    parser = argparse.ArgumentParser(
        description="Verify imported HireFlow workflows"
    )

    parser.add_argument(
        "export",
        type=Path,
        help="Path to the n8n round-trip export",
    )

    args = parser.parse_args()

    expected = load_expected()
    imported = load_imported(args.export)

    verify(expected, imported)


if __name__ == "__main__":
    main()
