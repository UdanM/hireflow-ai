
"""Create portable HireFlow workflow definitions from private exports."""

import copy
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

SOURCE = (
    Path.home()
    / "hireflow-exports-private"
    / "all_workflows.json"
)

OUTPUT = ROOT / "workflows"


WORKFLOWS = {
    "HireFlow AI - Production":
        ("01_email_processing.json", "HireFlowPublic01"),

    "HireFlow AI - Production Classifier":
        ("02_production_classifier.json", "HireFlowPublic02"),

    "HireFlow AI - Notification Service":
        ("03_notification_service.json", "HireFlowPublic03"),

    "HireFlow AI - Action Recovery":
        ("04_action_recovery.json", "HireFlowPublic04"),

    "HireFlow AI - Action Monitoring":
        ("05_action_monitoring.json", "HireFlowPublic05"),

    "HireFlow AI - Error Handler":
        ("06_error_handler.json", "HireFlowPublic06"),

    "HireFlow AI - Final Benchmark":
        ("07_final_benchmark.json", "HireFlowPublic07"),
}


STATIC_LABELS = {
    "Apply Rejection Label":
        "CONFIGURE_GMAIL_REJECTION_LABEL_ID",

    "Retry Rejection Label":
        "CONFIGURE_GMAIL_REJECTION_LABEL_ID",

    "Apply Manual Review Label":
        "CONFIGURE_GMAIL_REVIEW_LABEL_ID",

    "Retry Manual Review Label":
        "CONFIGURE_GMAIL_REVIEW_LABEL_ID",
}


SECRET_PATTERNS = [
    re.compile(r"AIza[A-Za-z0-9_-]{30,}"),
    re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{30,}\b"),
    re.compile(r"-----BEGIN .*PRIVATE KEY-----"),
    re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._-]{20,}", re.I),
    re.compile(r"\bGOCSPX-[A-Za-z0-9_-]+"),
    re.compile(r"\bya29\.[A-Za-z0-9._-]+"),
    re.compile(r"github_pat_[A-Za-z0-9_]+"),
    re.compile(r"\bLabel_\d+\b"),
    re.compile(r"[A-Za-z0-9_-]+\.apps\.googleusercontent\.com"),
]


POSITIVE_EXPRESSION_PATTERN = re.compile(
    r'=\{\{\s*\[\s*'
    r'\$json\.details\.category\s*===\s*"JOB_OFFER"\s*'
    r'\?\s*"(Label_\d+)"\s*'
    r':\s*"(Label_\d+)"\s*'
    r'\]\s*\}\}\s*'
)


def load_workflows():
    """Load and select the seven essential workflows."""

    data = json.loads(
        SOURCE.read_text(encoding="utf-8")
    )

    if isinstance(data, dict):
        data = [data]

    if not isinstance(data, list):
        raise ValueError("Unexpected workflow export format")

    selected = {}

    for workflow in data:
        name = workflow.get("name")

        if name not in WORKFLOWS:
            continue

        if name in selected:
            raise ValueError(f"Duplicate workflow: {name}")

        selected[name] = workflow

    missing = set(WORKFLOWS) - set(selected)

    if missing:
        raise ValueError(
            f"Missing workflows: {sorted(missing)}"
        )

    return selected


def build_id_mapping(workflows):
    """Map private workflow IDs to consistent public IDs."""

    mapping = {}

    for name, workflow in workflows.items():
        old_id = workflow.get("id")

        if not old_id:
            raise ValueError(
                f"Missing workflow ID: {name}"
            )

        if str(old_id) in mapping:
            raise ValueError("Duplicate original workflow ID")

        mapping[str(old_id)] = WORKFLOWS[name][1]

    return mapping


def remap_reference(reference, mapping):
    """Replace a private workflow reference with its public ID."""

    if isinstance(reference, dict):
        value = str(reference.get("value", ""))

        if value not in mapping:
            raise ValueError(
                "Unresolved subworkflow reference"
            )

        return {
            "__rl": True,
            "value": mapping[value],
            "mode": "id",
        }

    value = str(reference)

    if value not in mapping:
        raise ValueError("Unresolved workflow reference")

    return mapping[value]


def sanitize_positive_label(expression):
    """Preserve offer/interview selection without private IDs."""

    if not isinstance(expression, str):
        raise ValueError(
            "Unexpected positive label expression type"
        )

    match = POSITIVE_EXPRESSION_PATTERN.fullmatch(
        expression
    )

    if match is None:
        raise ValueError(
            "Unexpected positive label expression structure. "
            "Review privately before continuing."
        )

    offer_id, interview_id = match.groups()

    if offer_id == interview_id:
        raise ValueError(
            "Offer and interview labels must be distinct"
        )

    replacements = {
        offer_id: "CONFIGURE_GMAIL_OFFER_LABEL_ID",
        interview_id: "CONFIGURE_GMAIL_INTERVIEW_LABEL_ID",
    }

    return re.sub(
        r"Label_\d+",
        lambda match: replacements[match.group(0)],
        expression,
    )


def sanitize_node(node, mapping, stats):
    """Remove private configuration while preserving node logic."""

    node = copy.deepcopy(node)

    if "credentials" in node:
        node.pop("credentials")
        stats["credential_bindings"] += 1

    for key in ("webhookId", "notes"):
        node.pop(key, None)

    parameters = node.get("parameters", {})
    node_type = node.get("type", "")
    node_name = node["name"]

    # Remap subworkflow references.
    if node_type == "n8n-nodes-base.executeWorkflow":

        if "workflowId" not in parameters:
            raise ValueError(
                "Missing subworkflow reference"
            )

        parameters["workflowId"] = remap_reference(
            parameters["workflowId"],
            mapping,
        )

        stats["subworkflow_references"] += 1

    # Replace private Telegram chat IDs.
    if node_type == "n8n-nodes-base.telegram":

        if "chatId" not in parameters:
            raise ValueError(
                f"Missing Telegram chat ID: {node_name}"
            )

        parameters["chatId"] = (
            "CONFIGURE_TELEGRAM_CHAT_ID"
        )

        stats["telegram_chat_ids"] += 1

    # Sanitize Gmail label configuration.
    if node_type == "n8n-nodes-base.gmail":

        if node_name in STATIC_LABELS:

            original = parameters.get("labelIds")

            if (
                not isinstance(original, list)
                or len(original) != 1
            ):
                raise ValueError(
                    f"Unexpected label format: {node_name}"
                )

            parameters["labelIds"] = [
                STATIC_LABELS[node_name]
            ]

            stats["gmail_label_parameters"] += 1

        elif node_name == "Apply Positive Label":

            parameters["labelIds"] = (
                sanitize_positive_label(
                    parameters.get("labelIds")
                )
            )

            stats["gmail_label_parameters"] += 1
            stats["dynamic_label_expressions"] += 1

        else:
            raise ValueError(
                f"Unrecognized Gmail node: {node_name}"
            )

    return node


def sanitize_workflow(workflow, mapping, stats):
    """Construct a portable workflow without private state."""

    name = workflow["name"]

    settings = copy.deepcopy(
        workflow.get("settings") or {}
    )

    if settings.get("errorWorkflow"):

        settings["errorWorkflow"] = remap_reference(
            settings["errorWorkflow"],
            mapping,
        )

        stats["error_workflow_references"] += 1

    settings.pop("callerIds", None)

    stats["pinned_nodes"] += len(
        workflow.get("pinData") or {}
    )

    return {
        "id": WORKFLOWS[name][1],
        "name": name,
        "active": False,

        "nodes": [
            sanitize_node(node, mapping, stats)
            for node in workflow.get("nodes", [])
        ],

        "connections": copy.deepcopy(
            workflow.get("connections", {})
        ),

        "settings": settings,

        "pinData": {},
    }


def scan_for_secrets(content, filename):
    """Reject recognized secrets and private Gmail label IDs."""

    for pattern in SECRET_PATTERNS:

        if pattern.search(content):

            raise ValueError(
                f"Potential private value in {filename}. "
                "Inspect privately before continuing."
            )


def validate_workflows(workflows):
    """Validate nodes, connections and workflow dependencies."""

    expected_nodes = {
        "HireFlow AI - Production": 45,
        "HireFlow AI - Production Classifier": 9,
        "HireFlow AI - Notification Service": 3,
        "HireFlow AI - Action Recovery": 9,
        "HireFlow AI - Action Monitoring": 6,
        "HireFlow AI - Error Handler": 3,
        "HireFlow AI - Final Benchmark": 8,
    }

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    ids = {
        workflow["id"]
        for workflow in workflows
    }

    require(len(workflows) == 7, "Expected seven workflows")
    require(len(ids) == 7, "Duplicate workflow IDs")

    total_nodes = 0
    subworkflow_calls = 0
    error_references = 0
    dynamic_labels = 0

    for workflow in workflows:

        name = workflow["name"]
        nodes = workflow["nodes"]

        require(
            workflow["active"] is False,
            f"Active workflow: {name}",
        )

        require(
            not workflow.get("pinData"),
            f"Pinned data remains: {name}",
        )

        require(
            len(nodes) == expected_nodes[name],
            f"Unexpected node count: {name}",
        )

        total_nodes += len(nodes)

        node_names = {
            node["name"]
            for node in nodes
        }

        require(
            len(node_names) == len(nodes),
            f"Duplicate node names: {name}",
        )

        for node in nodes:

            require(
                "credentials" not in node,
                f"Credential binding remains: {node['name']}",
            )

            if node["type"] == "n8n-nodes-base.executeWorkflow":

                reference = node["parameters"]["workflowId"]

                if isinstance(reference, dict):
                    reference = reference["value"]

                require(
                    reference in ids,
                    f"Unresolved dependency: {node['name']}",
                )

                subworkflow_calls += 1

            if (
                node["type"] == "n8n-nodes-base.gmail"
                and node["name"] == "Apply Positive Label"
            ):

                expression = node["parameters"]["labelIds"]

                require(
                    "CONFIGURE_GMAIL_OFFER_LABEL_ID"
                    in expression,
                    "Missing offer label placeholder",
                )

                require(
                    "CONFIGURE_GMAIL_INTERVIEW_LABEL_ID"
                    in expression,
                    "Missing interview label placeholder",
                )

                require(
                    '$json.details.category === "JOB_OFFER"'
                    in expression,
                    "Positive label logic changed",
                )

                dynamic_labels += 1

        for source, connections in workflow["connections"].items():

            require(
                source in node_names,
                f"Missing connection source: {source}",
            )

            for outputs in connections.values():

                for branch in outputs:

                    for connection in branch or []:

                        require(
                            connection["node"] in node_names,
                            "Missing connection target",
                        )

        error_workflow = workflow["settings"].get(
            "errorWorkflow"
        )

        if error_workflow:

            require(
                error_workflow in ids,
                f"Unresolved error handler: {name}",
            )

            error_references += 1

        print(f"PASS: {name} ({len(nodes)} nodes)")

    require(total_nodes == 83, "Expected 83 nodes")
    require(subworkflow_calls == 4, "Expected four subworkflow calls")
    require(error_references == 3, "Expected three error references")
    require(dynamic_labels == 2, "Expected two dynamic label expressions")

    print("\nALL STRUCTURAL CHECKS PASSED")


def main():
    """Sanitize, validate and export the selected workflows."""

    workflows = load_workflows()

    mapping = build_id_mapping(workflows)

    stats = {
        "credential_bindings": 0,
        "pinned_nodes": 0,
        "subworkflow_references": 0,
        "error_workflow_references": 0,
        "telegram_chat_ids": 0,
        "gmail_label_parameters": 0,
        "dynamic_label_expressions": 0,
    }

    prepared = {}
    sanitized_workflows = []

    for name in WORKFLOWS:

        workflow = sanitize_workflow(
            workflows[name],
            mapping,
            stats,
        )

        filename = WORKFLOWS[name][0]

        content = json.dumps(
            workflow,
            indent=2,
            ensure_ascii=False,
        )

        scan_for_secrets(content, filename)

        prepared[filename] = content
        sanitized_workflows.append(workflow)

    # Validate everything before writing output files.
    validate_workflows(sanitized_workflows)

    OUTPUT.mkdir(parents=True, exist_ok=True)

    for filename, content in prepared.items():

        path = OUTPUT / filename

        path.write_text(
            content + "\n",
            encoding="utf-8",
        )

        print(f"Created: {filename}")

    print("\n=== SANITIZATION SUMMARY ===")

    print("Workflows exported:", len(prepared))

    for key, value in stats.items():
        print(f"{key}: {value}")

    print("\nWorkflow sanitization complete.")
    print("Manual privacy review remains required.")
    print("External credentials must be configured before activation.")


if __name__ == "__main__":
    main()
