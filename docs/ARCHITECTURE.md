
# System Architecture

## 1. Design Objectives

HireFlow AI was designed around five engineering objectives:

- Separate AI predictions from external action execution.
- Validate model responses before using them.
- Maintain auditable application state.
- Recover from eligible external service failures.
- Provide reproducible deployment and testing.

## 2. Deployment Architecture

```mermaid
flowchart LR
    Gmail[Gmail API]
    Gemini[Google Gemini API]
    Telegram[Telegram Bot API]
    Ollama[Host Ollama Service]
    Browser[Local Browser]

    subgraph Docker[Docker Compose Environment]
        N8N[n8n]
        DB[(PostgreSQL)]
        UI[Streamlit Dashboard]

        N8N -->|Read and write| DB
        UI -->|Restricted read access| DB
    end

    Gmail <-->|Email ingestion and labeling| N8N
    N8N -->|Cloud inference| Gemini
    N8N -->|Local inference| Ollama
    N8N -->|Notifications| Telegram

    Browser --> N8N
    Browser --> UI
```

PostgreSQL is not exposed through a published host port.

The n8n and dashboard interfaces are bound to localhost
in the default Compose configuration.

## 3. Workflow Architecture

| ID | Workflow | Nodes |
|---|---|---:|
| 01 | Email Processing | 45 |
| 02 | Production Classifier | 9 |
| 03 | Notification Service | 3 |
| 04 | Action Recovery | 9 |
| 05 | Action Monitoring | 6 |
| 06 | Error Handler | 3 |
| 07 | Final Benchmark | 8 |
| Total | | 83 |

The workflow separation allows classification,
notification, recovery and monitoring logic to be
maintained independently.

## 4. Email Processing Pipeline

```mermaid
flowchart TD
    A[Gmail Trigger]
    B[Extract and Clean Email Text]
    C[Save Email Metadata]
    D{New Email?}
    E[Prepare Classifier Input]
    F[Execute Production Classifier]
    G[Save Processing Run]
    H[Action Router]
    I[Register Authorized Action]
    J[Execute External Action]
    K[Record Action Result]
    L[Skip Duplicate]

    A --> B --> C --> D
    D -->|Yes| E --> F --> G --> H
    D -->|No| L
    H --> I --> J --> K
```

The Gmail message identifier is used to detect previously
registered emails.

Database uniqueness constraints and conflict handling
prevent duplicate email registration.

Duplicate detection does not provide complete
exactly-once processing semantics.

An interruption after email registration but before
classification can leave an email without a completed
processing run.

## 5. Hybrid AI Classification

The Production Classifier receives one prepared email
per invocation.

It requests independent predictions from:

- Google Gemini
- Local DeepSeek through Ollama

Each provider is instructed to return structured fields:

| Field | Purpose |
|---|---|
| category | Predicted classification |
| company | Explicitly identified company |
| position | Explicitly identified position |
| evidence | Supporting text from the email |

The response validators check:

- JSON structure
- Required fields
- Expected field types
- Allowed category values
- Evidence presence in the original email
- Relevant provider response metadata

A response failing validation is not treated as a valid
classification.

Evidence matching establishes that the quoted text occurs
in the email. It does not prove that the classification
is semantically correct.

## 6. Hybrid Selection Policy

```mermaid
flowchart TD
    A[Validated Model Results]
    B{Gemini Valid?}
    C[Select Gemini]
    D{DeepSeek Valid?}
    E[Select DeepSeek Fallback]
    F[Select UNCERTAIN]
    G[Evaluate Security and Action Policy]

    A --> B
    B -->|Yes| C
    B -->|No| D
    D -->|Yes| E
    D -->|No| F

    C --> G
    E --> G
    F --> G
```

Gemini is the primary classification provider.

DeepSeek provides an independent prediction and a fallback
when Gemini does not return a valid response.

This is a deterministic hybrid selection policy rather
than a trained ensemble model.

## 7. Action Authorization

The selected classification and authorized action are
separate outputs.

The policy evaluates:

- Detected prompt injection patterns.
- Primary model validation status.
- Selected classification.
- Independent model agreement.
- Uncertainty indicators.

| Condition | Authorized action |
|---|---|
| Detected suspicious input | MANUAL_REVIEW |
| Invalid primary model response | MANUAL_REVIEW |
| Valid job offer or interview after preceding checks | NOTIFY |
| Rejection independently verified by both models | LABEL_REJECTION |
| Rejection without independent verification | MANUAL_REVIEW |
| Uncertain classification | MANUAL_REVIEW |
| Job recommendation | KEEP |
| OTHER with a valid UNCERTAIN DeepSeek prediction | MANUAL_REVIEW |
| Other ordinary cases | KEEP |

Rules are evaluated according to their implemented
precedence.

A fallback prediction may therefore be recorded even
when the policy authorizes only manual review.

## 8. External Action Mapping

| Authorized action | Application behaviour |
|---|---|
| NOTIFY | Recruitment notification and positive Gmail label |
| LABEL_REJECTION | Apply rejection Gmail label |
| MANUAL_REVIEW | Review Gmail label and review notification |
| KEEP | No external Gmail or Telegram action |

The language models do not directly invoke Gmail or
Telegram tools.

The workflow executes predefined operations selected by
the deterministic decision engine.

## 9. Database Architecture

```mermaid
erDiagram
    EMAILS ||--o{ PROCESSING_RUNS : has
    EMAILS ||--o{ ACTION_LOGS : has
    ACTION_LOGS ||--o{ ACTION_ATTEMPTS : records

    EMAILS {
        bigint id PK
        string gmail_message_id
    }

    PROCESSING_RUNS {
        bigint id PK
        bigint email_id FK
        string predicted_category
        string authorized_action
    }

    ACTION_LOGS {
        bigint id PK
        bigint email_id FK
        string action_type
        string status
    }

    ACTION_ATTEMPTS {
        bigint id PK
        bigint action_id FK
        int attempt_number
    }

    SYSTEM_ALERTS {
        bigint id PK
    }
```

The diagram is a simplified logical representation.
The SQL initialization file is the authoritative schema.

### Table Responsibilities

| Table | Responsibility |
|---|---|
| emails | Registered email metadata and deduplication |
| processing_runs | Classification and authorization results |
| action_logs | External action lifecycle and current state |
| action_attempts | Individual action execution attempts |
| system_alerts | Recorded monitoring notifications |

The stale_pending_actions view identifies actions
requiring operational investigation.

The complete schema is defined in:

    database/init/01_schema.sql

## 10. Action Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PENDING: Register action
    PENDING --> COMPLETED: Successful execution
    PENDING --> FAILED: Confirmed failure
    PENDING --> UNKNOWN: Ambiguous external result
    FAILED --> PENDING: Eligible retry claimed
    COMPLETED --> [*]
    UNKNOWN --> [*]
```

Not every failed action is eligible for retry.

Eligibility depends on action type, error classification,
attempt count and retry timing.

The database implements action lifecycle operations through
six functions:

| Function | Responsibility |
|---|---|
| register_action | Register action and initial attempt |
| complete_action | Record successful execution |
| fail_action | Record failure and retry eligibility |
| claim_retry | Claim an eligible retry |
| reconcile_interrupted_action | Reconcile confirmed interrupted execution |
| fail_action_validation | Record invalid action configuration |

Database transactions and row-level locking are used to
coordinate action state changes.

## 11. Recovery and Retry Policy

The Action Recovery workflow periodically claims eligible
failed Gmail labeling actions.

The retry claim uses row-level locking with SKIP LOCKED
to avoid multiple recovery workers claiming the same row
at the same time.

The implemented retry policy includes:

- Limited retries for transient Gmail failures.
- Delayed retries for rate limiting.
- Non-retryable authentication and validation failures.
- A maximum attempt limit.
- No automatic retries for ambiguous Telegram delivery.

Gmail labeling operations are generally suitable for
reapplication because adding an existing label does not
create a second copy of the label.

Telegram notifications are not automatically retried
after ambiguous delivery because the original message
may already have been delivered.

## 12. Monitoring and Error Handling

Action Monitoring checks for stale pending actions and
reports them through Telegram.

A stale action is not automatically considered safe to
retry solely because its execution has taken too long.

Interrupted actions require reconciliation after the
operator confirms that the original execution is no
longer running.

The Error Handler reports workflow-level failures.

Monitoring cannot guarantee detection of an outage
when the n8n service itself is unavailable.

## 13. Dashboard Architecture

```mermaid
flowchart TD
    A[Streamlit Pages]
    B[Analytics Service]
    C[Benchmark Service]
    D[Database Service]
    E[(PostgreSQL)]
    F[Synthetic Benchmark JSON]

    A --> B --> D --> E
    A --> C --> F
```

The dashboard separates presentation logic, database
access, analytics queries and benchmark processing.

The dashboard database role has restricted read access
to the required application tables and monitoring view.

The role does not have application table write
permissions.

Historical benchmark data is loaded from a versioned
JSON file rather than being presented as live model
evaluation.

## 14. Automated Quality Assurance

The project includes:

- Public workflow configuration validation.
- Sanitization regression tests.
- Private-to-public workflow integrity verification.
- Release metadata validation.
- Repository secret scanning.
- Docker integration testing.
- Dashboard service and interface testing.
- Workflow import and re-export verification.

The integration suite creates an isolated deployment
without requiring live external service credentials.

## 15. Architectural Limitations

The application does not implement a distributed
transaction spanning PostgreSQL, Gmail and Telegram.

External actions can succeed even when recording their
completion fails.

Action completion and failure functions do not currently
require an expected attempt number, leaving a potential
stale-execution race during reconciliation.

The application database role has elevated PostgreSQL
privileges in the default deployment.

The dashboard's table-level read permissions do not
provide complete sensitive-field isolation.

The hybrid classifier depends on model behaviour and
provider availability.

The implemented security controls reduce specific risks
but do not constitute a complete security boundary.
