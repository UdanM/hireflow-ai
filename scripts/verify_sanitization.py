
"""Compare private and public workflows locally.

Only explicitly permitted privacy-related changes are allowed.
Private values are never printed.
"""

import argparse
import copy
import json
import re
import sys
from pathlib import Path

from validate_workflows import (
    EXPECTED_WORKFLOWS,
    EXPECTED_STATIC_LABELS,
    EXPECTED_DYNAMIC_LABELS,
    WORKFLOW_DIR,
    load_workflows,
    validate_workflows,
)


DEFAULT_SOURCE = (
    Path.home()
    / "hireflow-exports-private"
    / "all_workflows.json"
)


class IntegrityError(Exception):
    pass


def require(condition, message):

    if not condition:
        raise IntegrityError(message)


def load_private(path):

    data = json.loads(
        path.read_text(encoding="utf-8")
    )

    require(
        isinstance(data, list),
        "Expected an array of private workflows",
    )

    expected_names = {
        metadata[0]
        for metadata in EXPECTED_WORKFLOWS.values()
    }

    result = {}

    for workflow in data:

        name = workflow["name"]

        if name not in expected_names:
            continue

        require(
            name not in result,
            f"Duplicate private workflow: {name}",
        )

        result[name] = workflow

    require(
        set(result) == expected_names,
        "Missing expected private workflows",
    )

    return result


def build_id_mapping(private, public):

    mapping = {}

    for workflow in public.values():

        original_id = private[
            workflow["name"]
        ]["id"]

        require(
            original_id not in mapping,
            "Duplicate private workflow ID",
        )

        mapping[original_id] = workflow["id"]

    return mapping


def normalize_reference(reference, mapping):

    if isinstance(reference, dict):

        value = reference["value"]

        require(
            value in mapping,
            "Unknown private workflow dependency",
        )

        return {
            "__rl": True,
            "value": mapping[value],
            "mode": "id",
        }

    require(
        reference in mapping,
        "Unknown private workflow dependency",
    )

    return mapping[reference]


def compare_positive_labels(original, sanitized, context):

    original_pattern = re.compile(
        r'=\{\{\s*\[\s*'
        r'\$json\.details\.category\s*===\s*"JOB_OFFER"\s*'
        r'\?\s*"(Label_\d+)"\s*'
        r':\s*"(Label_\d+)"\s*'
        r'\]\s*\}\}\s*'
    )

    require(
        isinstance(original, str),
        f"Invalid original positive label: {context}",
    )

    match = original_pattern.fullmatch(original)

    require(
        match is not None,
        f"Unexpected original positive label: {context}",
    )

    offer_id, interview_id = match.groups()

    require(
        offer_id != interview_id,
        f"Original positive labels are identical: {context}",
    )

    expected = original.replace(
        f'"{offer_id}"',
        '"CONFIGURE_GMAIL_OFFER_LABEL_ID"',
    ).replace(
        f'"{interview_id}"',
        '"CONFIGURE_GMAIL_INTERVIEW_LABEL_ID"',
    )

    require(
        expected == sanitized,
        f"Positive label logic changed: {context}",
    )


def compare_node(
    original,
    sanitized,
    workflow_id,
    mapping,
    context,
):

    expected = copy.deepcopy(original)

    # These properties may contain private information.

    for field in (
        "credentials",
        "webhookId",
        "notes",
    ):

        expected.pop(field, None)

    parameters = expected["parameters"]

    actual_parameters = sanitized["parameters"]

    node_type = expected["type"]

    key = (workflow_id, expected["name"])

    if node_type == "n8n-nodes-base.executeWorkflow":

        parameters["workflowId"] = normalize_reference(
            parameters["workflowId"],
            mapping,
        )

    if node_type == "n8n-nodes-base.telegram":

        parameters["chatId"] = (
            actual_parameters["chatId"]
        )

    if node_type == "n8n-nodes-base.gmail":

        if key in EXPECTED_STATIC_LABELS:

            original_labels = parameters["labelIds"]

            require(
                isinstance(original_labels, list)
                and len(original_labels) == 1
                and isinstance(original_labels[0], str)
                and re.fullmatch(
                    r"Label_\d+",
                    original_labels[0],
                ) is not None,
                f"Unexpected original static label: {context}",
            )

            parameters["labelIds"] = [
                EXPECTED_STATIC_LABELS[key]
            ]

        elif key in EXPECTED_DYNAMIC_LABELS:

            compare_positive_labels(
                parameters["labelIds"],
                actual_parameters["labelIds"],
                context,
            )

            parameters["labelIds"] = (
                actual_parameters["labelIds"]
            )

    # Everything else must remain exactly the same.

    all_fields = set(expected) | set(sanitized)

    for field in sorted(all_fields):

        require(
            field in expected
            and field in sanitized
            and expected[field] == sanitized[field],
            f"Unexpected node modification: "
            f"{context}/{field}",
        )


def compare_settings(
    original,
    sanitized,
    mapping,
    context,
):

    expected = copy.deepcopy(
        original.get("settings") or {}
    )

    if expected.get("errorWorkflow"):

        reference = expected["errorWorkflow"]

        require(
            reference in mapping,
            f"Unknown private error handler: {context}",
        )

        expected["errorWorkflow"] = mapping[reference]

    # The current sanitizer removes private caller IDs.
    # A restricted caller policy must not lose its permissions.

    if expected.get("callerPolicy") == "workflowsFromAList":

        caller_ids = expected.get("callerIds")

        if isinstance(caller_ids, str):

            caller_ids = [
                value.strip()
                for value in caller_ids.split(",")
                if value.strip()
            ]

        require(
            isinstance(caller_ids, list)
            and bool(caller_ids),
            f"Invalid original caller list: {context}",
        )

        require(
            all(value in mapping for value in caller_ids),
            f"Private caller cannot be mapped: {context}",
        )

        expected_callers = {
            mapping[value]
            for value in caller_ids
        }

        actual_callers = (
            sanitized.get("settings") or {}
        ).get("callerIds")

        if isinstance(actual_callers, str):

            actual_callers = [
                value.strip()
                for value in actual_callers.split(",")
                if value.strip()
            ]

        require(
            isinstance(actual_callers, list)
            and set(actual_callers) == expected_callers,
            f"Restricted caller permissions changed: {context}",
        )

        expected["callerIds"] = (
            sanitized["settings"]["callerIds"]
        )

    else:

        expected.pop("callerIds", None)

    actual = sanitized.get("settings") or {}

    require(
        expected == actual,
        f"Unexpected workflow settings modification: {context}",
    )


def compare_workflows(private, public):

    mapping = build_id_mapping(
        private,
        public,
    )

    total_nodes = 0

    for filename, sanitized in public.items():

        name = sanitized["name"]

        original = private[name]

        require(
            sanitized["id"] == mapping[original["id"]],
            f"Incorrect workflow ID mapping: {name}",
        )

        require(
            original["connections"]
            == sanitized["connections"],
            f"Workflow connections changed: {name}",
        )

        original_nodes = {
            node["name"]: node
            for node in original["nodes"]
        }

        sanitized_nodes = {
            node["name"]: node
            for node in sanitized["nodes"]
        }

        require(
            len(original_nodes) == len(original["nodes"]),
            f"Duplicate original node names: {name}",
        )

        require(
            set(original_nodes) == set(sanitized_nodes),
            f"Workflow node collection changed: {name}",
        )

        for node_name, node in sanitized_nodes.items():

            compare_node(
                original_nodes[node_name],
                node,
                sanitized["id"],
                mapping,
                f"{name}/{node_name}",
            )

            total_nodes += 1

        compare_settings(
            original,
            sanitized,
            mapping,
            name,
        )

        print(
            f"PASS: {name} "
            f"({len(sanitized_nodes)} nodes)"
        )

    print("\n=== SANITIZATION INTEGRITY SUMMARY ===")

    print("Workflows compared:", len(public))

    print("Nodes compared:", total_nodes)

    print("Connections preserved: YES")

    print("Non-allowlisted node properties preserved: YES")

    print("Workflow settings preserved: YES")

    print("Positive label logic preserved: YES")

    print("\nALL SANITIZATION INTEGRITY CHECKS PASSED")


def main():

    parser = argparse.ArgumentParser(
        description="Verify local sanitization integrity"
    )

    parser.add_argument(
        "--source",
        type=Path,
        default=DEFAULT_SOURCE,
    )

    args = parser.parse_args()

    try:

        private = load_private(args.source)

        public = load_workflows(WORKFLOW_DIR)

        validate_workflows(
            public,
            verbose=False,
        )

        compare_workflows(
            private,
            public,
        )

    except Exception as error:

        # Avoid printing arbitrary exception values that
        # might contain private configuration data.

        if isinstance(error, IntegrityError):

            print(
                f"INTEGRITY CHECK FAILED: {error}",
                file=sys.stderr,
            )

        else:

            print(
                "INTEGRITY CHECK FAILED: "
                f"{type(error).__name__}",
                file=sys.stderr,
            )

        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
