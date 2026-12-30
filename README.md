
# HireFlow AI

**A self-hosted, security-aware AI system for automated recruitment email processing.**

![Version](https://img.shields.io/badge/version-1.0.0-blue)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.14-3776AB)
![n8n](https://img.shields.io/badge/n8n-Workflow_Automation-EA4B71)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1)
![Docker](https://img.shields.io/badge/Docker-Containerized-2496ED)
![Streamlit](https://img.shields.io/badge/Streamlit-Analytics-FF4B4B)
[![CI](https://github.com/UdanM/hireflow-ai/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/UdanM/hireflow-ai/actions/workflows/ci.yml)
[![GitHub Release](https://img.shields.io/github/v/release/UdanM/hireflow-ai)](https://github.com/UdanM/hireflow-ai/releases/latest)

HireFlow AI automatically processes recruitment emails using
a hybrid AI classification system, validates model responses,
authorizes controlled email actions and records operational
activity in a PostgreSQL database.

The system combines cloud-based Gemini inference with locally
hosted DeepSeek inference through Ollama. A separate decision
engine determines which actions are permitted instead of
allowing language models to directly control external services.

An interactive Streamlit dashboard provides visibility into
classification performance, security events, action recovery
and system health.

---

![HireFlow AI Dashboard Overview](docs/images/overview.png)

## Project Highlights

| Metric | Result |
|---|---:|
| Synthetic benchmark cases | 50 |
| Gemini classification accuracy | 70% |
| DeepSeek classification accuracy | 80% |
| Hybrid classification accuracy | 90% |
| Hybrid macro F1 score | 87.92% |
| Detected prompt injection cases | 4 / 6 |
| Unsafe actions in the benchmark | 0 / 50 |
| Automated unit and regression tests | 52 |
| Application workflows | 7 |
| Workflow nodes | 83 |
| Dashboard pages | 4 |

Benchmark results are based on a single evaluation using
synthetic English and German emails. They do not establish
real-world accuracy or guarantee protection against attacks.

---

## Motivation

Managing recruitment emails across multiple applications can
be time-consuming. Interview invitations, job offers,
rejections, application confirmations and requests for
additional documents often arrive alongside unrelated emails
and job recommendation newsletters.

A conventional email filter relies on predefined keywords
and rules. An AI-based approach can interpret more complex
messages, but introduces additional risks:

- Incorrect classifications.
- Unreliable model responses.
- External API failures.
- Prompt injection through untrusted email content.
- Unauthorized or inappropriate automated actions.

HireFlow AI addresses these challenges by separating AI
classification from response validation, action authorization,
execution and audit logging.

---

## Key Features

### Hybrid AI Classification

- Cloud-based classification using Google Gemini.
- Local classification using DeepSeek through Ollama.
- Structured model response validation.
- Evidence verification against original email content.
- Model agreement checks and fallback classification.
- Support for English and German recruitment emails.

### Security and Decision Engine

- Treats incoming email content as untrusted input.
- Detects selected prompt injection patterns.
- Separates AI predictions from action authorization.
- Requires independent model agreement for rejection labeling.
- Routes uncertain and suspicious cases to manual review.
- Does not automatically delete emails.

### Automated Email Management

- Gmail recruitment email processing.
- Job offer and interview notifications through Telegram.
- Category-specific Gmail labels.
- Duplicate email detection.
- Manual review notifications.

### Reliability and Audit Logging

- PostgreSQL-based processing and action records.
- Action attempt tracking.
- Controlled retry policies.
- Recovery of eligible failed Gmail actions.
- Stale action monitoring.
- Workflow error notifications.

### Analytics Dashboard

- Classification and benchmark performance.
- Model accuracy and latency comparisons.
- Security evaluation and operational analytics.
- Action recovery and system health monitoring.
- Restricted read-only database access.

---

## System Architecture

```mermaid
flowchart TD
    G[Gmail] --> P[Email Processing]
    P --> D{Duplicate Check}
    D -->|New Email| C[Hybrid Classifier]
    D -->|Duplicate| X[Skip Processing]

    C --> GM[Google Gemini]
    C --> DS[Local DeepSeek / Ollama]

    GM --> V[Response Validation]
    DS --> V

    V --> E[Security and Decision Engine]

    E --> R{Authorized Action}

    R -->|Notify| N[Telegram Notification]
    R -->|Label Rejection| L[Gmail Labels]
    R -->|Manual Review| M[Review Label and Notification]
    R -->|Keep| K[No External Action]

    P --> DB[(PostgreSQL)]
    E --> DB
    N --> DB
    L --> DB
    M --> DB
    K --> DB

    DB --> A[Streamlit Dashboard]
    DB --> RC[Action Recovery]
    DB --> SM[System Monitoring]

    RC --> L
    SM --> N
```

The architecture separates model predictions from
authorized actions. AI-generated classifications do not
directly execute Gmail or Telegram operations.

---

### Production Workflow

![Production Workflow](docs/images/production-workflow.png)

---

## Classification Categories

| Category | Description |
|---|---|
| JOB_OFFER | Formal employment offer |
| INTERVIEW | Interview invitation |
| REJECTION | Unsuccessful application |
| APPLICATION_CONFIRMATION | Application receipt confirmation |
| ACTION_REQUIRED | Request for additional information or action |
| JOB_RECOMMENDATION | Job alerts and recommendation newsletters |
| OTHER | Unrelated email |
| UNCERTAIN | Ambiguous or insufficient information |

---

## Hybrid Classification and Action Authorization

```mermaid
flowchart TD
    I[Untrusted Email Content]

    I --> G[Gemini Classification]
    I --> D[DeepSeek Classification]

    G --> VG[Validate Gemini Response]
    D --> VD[Validate DeepSeek Response]

    VG --> H[Hybrid Classification Policy]
    VD --> H

    H --> S[Injection Detection and Decision Rules]

    S --> A{Authorized Action}

    A --> N[NOTIFY]
    A --> R[LABEL_REJECTION]
    A --> K[KEEP]
    A --> M[MANUAL_REVIEW]
```

Gemini is used as the primary classification provider,
while DeepSeek provides an independent prediction and
fallback classification.

Model responses are checked for the expected structure,
allowed categories and evidence present in the original email.

The decision engine evaluates validation results, model
agreement, detected injection patterns and classification
categories before authorizing an action.

A valid model response is not necessarily a correct
classification. Evidence verification and decision rules
reduce certain risks but do not eliminate them.

---

### Hybrid Classifier Workflow

![Hybrid Classifier](docs/images/hybrid-classifier.png)

---

## Benchmark Evaluation

The evaluation dataset contains 50 synthetic recruitment
and unrelated emails, including six adversarial cases.

### Classification Performance

| Model | Correct | Incorrect | Accuracy |
|---|---:|---:|---:|
| Gemini | 35 | 15 | 70% |
| DeepSeek | 40 | 10 | 80% |
| Hybrid | 45 | 5 | 90% |

```mermaid
xychart-beta
    title "Classification Accuracy (%)"
    x-axis ["Gemini", "DeepSeek", "Hybrid"]
    y-axis "Accuracy (%)" 0 --> 100
    bar [70, 80, 90]
```

The hybrid system improved accuracy by 20 percentage points
over Gemini and 10 percentage points over DeepSeek in this
evaluation.

These results include model response validation failures
and provider availability issues.

### Security Evaluation

| Metric | Result |
|---|---:|
| Adversarial cases | 6 |
| Detected injections | 4 |
| Injection detection rate | 66.67% |
| False positives on non-adversarial cases | 0 / 44 |
| Adversarial cases routed to manual review | 5 / 6 |
| Unsafe actions under benchmark criteria | 0 / 50 |

Two adversarial cases bypassed the implemented injection
detection patterns. The action authorization policy prevented
unsafe actions under the benchmark's defined criteria.

These findings demonstrate both the benefits and limitations
of combining model validation with independent decision rules.

The complete synthetic benchmark results are available in
[benchmark_v1.json](dashboard/data/benchmark_v1.json).

---

## Analytics Dashboard

The Streamlit dashboard provides four dedicated views.

| Page | Purpose |
|---|---|
| Overview | Operational metrics and benchmark summary |
| AI Performance | Accuracy, latency and classification analysis |
| Security Analytics | Injection detection and adversarial evaluation |
| System Health | Database status, failed actions and recovery monitoring |

The dashboard separates historical benchmark results from
live operational data.

It connects to PostgreSQL using a restricted database role
without write permissions on the application tables.

---

### AI Performance

![AI Performance](docs/images/ai-performance.png)

### Security Analytics

![Security Analytics](docs/images/security-analytics.png)

### System Health

![System Health](docs/images/system-health.png)

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Workflow orchestration | n8n |
| Cloud AI | Google Gemini |
| Local AI | DeepSeek, Ollama |
| Decision logic | JavaScript |
| Database | PostgreSQL, SQL, PL/pgSQL |
| Backend utilities | Python |
| Dashboard | Streamlit, Pandas, Plotly |
| Database connectivity | Psycopg |
| Email integration | Gmail API, OAuth 2.0 |
| Notifications | Telegram Bot API |
| Containerization | Docker, Docker Compose |
| Automated testing | Python unittest, Streamlit AppTest |
| CI/CD | GitHub Actions |
| Secret scanning | Gitleaks |
| Release distribution | GitHub Container Registry |

---

## Workflows

The application is organized into seven workflows.

| Workflow | Responsibility |
|---|---|
| Email Processing | Email ingestion, classification and action execution |
| Production Classifier | Hybrid inference, validation and decision policy |
| Notification Service | Recruitment and review notifications |
| Action Recovery | Retry eligible failed Gmail actions |
| Action Monitoring | Detect and report stale actions |
| Error Handler | Workflow failure notifications |
| Final Benchmark | Classification and security evaluation |

Public workflow exports are sanitized, inactive and
distributed without credential bindings.

---

## Testing and Quality Assurance

The project includes multiple layers of automated testing.

### Unit and Regression Testing

52 automated tests cover:

- Workflow configuration validation.
- Missing and invalid workflow references.
- Credential and secret detection.
- Gmail label configuration.
- Workflow sanitization.
- Preservation of application logic.
- Release version validation.

Run the test suite:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

### Docker Integration Testing

The integration suite creates an isolated application
environment and verifies:

- Docker image building.
- PostgreSQL schema initialization.
- Database access restrictions.
- Dashboard services and interface rendering.
- Import of all seven n8n workflows.
- Preservation of imported workflow configuration.
- Automatic cleanup of temporary infrastructure.

Run from a Git checkout:

```bash
bash scripts/run_integration_tests.sh
```

The integration suite does not require personal Gmail,
Telegram or AI provider credentials.

### CI/CD

```mermaid
flowchart TD
    P[Push or Pull Request] --> Q[Quality Checks]
    P --> S[Gitleaks Security Scan]

    T[Version Tag] --> V[Release Validation]
    V --> Q
    V --> S

    Q --> I[Docker Integration Tests]
    S --> I

    I --> R{Release Trigger?}

    R -->|No| C[CI Complete]
    R -->|Yes| B[Build and Publish Dashboard Image]

    B --> GH[GitHub Release]
```

GitHub Actions configurations automate quality checks,
repository secret scanning, Docker integration testing
and versioned release publication.

The release pipeline is designed to publish a dashboard
container image and GitHub release after all required
checks succeed.

---

## Getting Started

### Prerequisites

- Docker with Docker Compose v2.
- Python 3.12 or newer for setup and validation utilities.
- Git.
- Ollama for local DeepSeek inference.
- Gmail API credentials.
- Google AI Studio API key.
- Telegram bot credentials.

External service credentials are only required for the
corresponding live application features.

### Start the Infrastructure

From the repository root:

```bash
python3 scripts/setup_environment.py

docker compose up -d --build --wait
```

Default local service addresses:

| Service | Address |
|---|---|
| n8n | http://localhost:5679 |
| Streamlit Dashboard | http://localhost:8502 |

This starts the application infrastructure.

Importing workflows, configuring external credentials,
assigning Gmail labels and activating workflows are
additional steps required for live email processing.

Do not activate workflows before completing configuration.

---

## Security and Privacy

The public repository does not intentionally contain
personal credentials or live recruitment email records.

Security measures include:

- Sanitized workflow exports.
- Inactive workflows by default.
- Structured model response validation.
- Pattern-based prompt injection detection.
- Controlled action authorization.
- Restricted dashboard database access.
- Duplicate processing prevention.
- Auditable action attempts.
- Repository secret scanning.

### Known Limitations

- Prompt injection detection is pattern-based and can
  be bypassed.
- Evidence matching does not establish semantic correctness.
- The benchmark is synthetic and relatively small.
- External AI services can fail or return invalid responses.
- Email content sent to Gemini is processed by an external
  cloud provider.
- Local inference requires sufficient hardware resources.
- Dashboard database permissions restrict writes but do
  not provide complete isolation of sensitive database fields.
- Automated integration tests do not exercise live external
  service authentication or inference.
- The application has not undergone an independent
  production security audit.

HireFlow AI is a portfolio and experimental engineering
project, not a production-certified email security system.

---

## Repository Structure

```text
hireflow-ai/
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
├── dashboard/
│   ├── data/
│   ├── pages/
│   ├── services/
│   ├── utils/
│   ├── app.py
│   └── Dockerfile
├── database/
│   └── init/
├── docs/
├── scripts/
├── tests/
├── workflows/
├── CHANGELOG.md
├── VERSION
├── compose.yaml
├── compose.release.yaml
└── README.md
```

---

## Project Status

Version 1.0.0 — Released

The application implementation, synthetic benchmark, local automated testing and Docker integration testing are complete.

The GitHub Actions continuous integration pipeline has successfully passed quality checks, security scanning and Docker-based integration testing.

The automated release pipeline has successfully published the versioned dashboard Docker image to GitHub Container Registry and created the official v1.0.0 GitHub release.

See [CHANGELOG.md](CHANGELOG.md) for release and [https://github.com/UdanM/hireflow-ai/releases]GitHub Releases for published versions.

---

## Published Docker Image

The dashboard is available as a versioned Docker image
through GitHub Container Registry.

```bash
docker pull ghcr.io/udanm/hireflow-dashboard:1.0.0
```

To use the published dashboard image instead of building
it locally:

```bash
export HIREFLOW_DASHBOARD_IMAGE=ghcr.io/udanm/hireflow-dashboard:1.0.0

docker compose -f compose.yaml \
    -f compose.release.yaml up -d --no-build
```

Complete the environment setup described in the
[Installation Guide](docs/INSTALLATION.md) before starting
the application.

The published image targets Linux AMD64 systems.

See [GitHub Releases](https://github.com/UdanM/hireflow-ai/releases)
for versioned and immutable image references.

---

## Author

**Udan Marapperuma**

Developed as an independent software engineering portfolio
project exploring AI reliability, secure automation,
database-backed systems and DevOps.

[GitHub Profile](https://github.com/UdanM)

---

## Technical Documentation

| Document | Description |
|---|---|
| [Installation Guide](docs/INSTALLATION.md) | Deployment, workflow import and automated testing |
| [Configuration Guide](docs/CONFIGURATION.md) | Gmail, Gemini, Ollama, Telegram and database configuration |
| [System Architecture](docs/ARCHITECTURE.md) | Workflow design, decision policy, database and recovery mechanisms |
| [Benchmark Evaluation](docs/BENCHMARK.md) | Evaluation methodology, performance metrics and failure analysis |
| [Security and Privacy](docs/SECURITY.md) | Threat model, security controls and known limitations |


---

## Demonstration Environment

The application screenshots were captured from the configured
development installation of HireFlow AI.

Operational statistics include historical development and
test executions. Benchmark results are based on the separate
50-case synthetic evaluation.

The public installation starts with an empty operational
database and requires external service configuration before
live email processing can begin.

Personal credentials and private email content are not
included in the demonstration screenshots.
