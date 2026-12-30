
# Security and Privacy

## 1. Security Objectives

HireFlow AI aims to reduce the risks associated with
allowing language models to influence automated email
management.

Its primary security objectives are:

- Prevent direct model control of external services.
- Detect selected adversarial email patterns.
- Restrict inappropriate automated actions.
- Preserve auditable application state.
- Protect credentials from accidental publication.
- Restrict dashboard database privileges.

The project is not a production-certified security
system and has not undergone an independent security
audit.

## 2. Threat Model

Email content is treated as untrusted input.

An external sender may attempt to influence the AI
classifier through instructions embedded in an email.

Potential threats include:

| Threat | Potential impact |
|---|---|
| Prompt injection | Manipulated model predictions |
| False recruitment classification | Incorrect notification |
| False rejection classification | Incorrect Gmail label |
| Malformed model response | Invalid processing state |
| Provider failure | Missing or delayed classification |
| Duplicate processing | Repeated actions |
| Ambiguous external failure | Duplicate notification |
| Credential exposure | Unauthorized service access |
| Excessive database permissions | Unauthorized data modification |
| Execution history exposure | Disclosure of email content |

The threat model focuses on application-level risks.

It does not assume protection against a compromised
host, malicious administrator or compromised external
service provider.

## 3. Trust Boundaries

```mermaid
flowchart TD
    U[Untrusted Email Content]

    subgraph AI[Untrusted Model Output]
        G[Gemini]
        D[DeepSeek]
    end

    subgraph Policy[Application-Controlled Decision Layer]
        V[Response Validation]
        S[Injection Detection]
        P[Action Authorization]
    end

    subgraph Execution[Controlled External Operations]
        E[Gmail Labeling]
        T[Telegram Notification]
    end

    U --> G
    U --> D
    G --> V
    D --> V
    V --> S --> P
    P --> E
    P --> T
```

The decision layer controls the available external
operations.

It is not a guarantee that every authorized operation
is semantically appropriate.

## 4. Structured Response Validation

Model responses are checked before their classifications
are used.

The validators reject responses that fail the expected
structure, category constraints or evidence requirements.

Evidence must occur in the original email.

This prevents some fabricated evidence from being
accepted.

However, an attacker may include misleading text that
satisfies the evidence matching requirement.

Evidence validation is therefore a limited consistency
check rather than proof of classification correctness.

## 5. Prompt Injection Detection

The implemented detector recognizes selected suspicious
instruction patterns in email content.

Detected suspicious input is routed to manual review.

The detector is pattern-based and can miss:

- Unrecognized wording.
- Instructions in other languages.
- Indirect manipulation.
- Obfuscated instructions.
- Context-dependent adversarial content.

The recorded benchmark detected four of six adversarial
cases.

The detector must not be treated as a comprehensive
prompt injection defense.

## 6. Separation of Prediction and Authorization

The AI models produce structured classifications.

They do not receive unrestricted access to Gmail,
Telegram or PostgreSQL operations.

A deterministic policy selects an allowed application
action.

Important controls include:

- Manual review for detected suspicious input.
- Manual review when the primary model fails validation.
- Independent model agreement for rejection labeling.
- Restricted action categories.
- No automated email deletion.

A valid but manipulated primary prediction may still
authorize an inappropriate positive notification if
the injection detector does not recognize the attack.

The policy reduces certain risks but cannot eliminate
all incorrect actions.

## 7. Credential Management

External service credentials are configured through n8n
credential management.

Database environment files are generated locally.

The public repository contains example environment files
rather than configured database passwords.

The workflow sanitization process removes credential
bindings and replaces account-specific configuration
identifiers.

Public workflows are distributed inactive.

Configured workflow exports must be reviewed before
sharing because they may contain private identifiers,
embedded credentials or execution-related information.

## 8. Repository Security

The project uses:

- Git ignore rules for local environment files.
- Workflow sanitization.
- Workflow configuration validation.
- Sanitization regression tests.
- Private-to-public integrity verification.
- Gitleaks secret scanning.
- Restricted GitHub Actions job permissions.

Secret scanning detects recognized patterns.

A successful scan does not prove that all confidential
information or personal data has been removed.

Manual privacy review remains necessary before
publication.

## 9. Database Access Control

The dashboard uses a dedicated PostgreSQL role:

    hireflow_dashboard

The role receives read access to required application
tables and the monitoring view.

It does not receive application table write permissions.

Automated tests verify relevant table privileges,
role attributes and selected function restrictions.

The default application database role is created through
the PostgreSQL bootstrap configuration and has elevated
privileges.

A production deployment should replace it with a
dedicated least-privilege application role.

The dashboard role's table-level read permissions may
permit access to sensitive fields even when those fields
are not displayed by the dashboard.

Column-level restrictions or dedicated reporting views
would provide stronger data isolation.

## 10. External Action Reliability

Database records track authorized actions and individual
execution attempts.

The application distinguishes confirmed failures from
ambiguous external outcomes.

Eligible Gmail labeling failures can be retried under
controlled conditions.

Ambiguous Telegram outcomes are not automatically
retried because the original message may already have
been delivered.

The application does not guarantee exactly-once
external execution.

An external operation can succeed while the corresponding
database update fails.

Reconciliation requires confirmation that the original
execution is no longer active.

## 11. Network Exposure

The default Compose deployment binds n8n and Streamlit
to localhost.

PostgreSQL is not exposed through a published host port.

These settings reduce unintended network exposure but
do not replace authentication or host security.

Remote deployment requires additional controls, including
appropriate authentication, HTTPS, firewall configuration
and secure network access.

Do not expose the Ollama API publicly without suitable
access controls.

## 12. Data Privacy

The hybrid architecture uses both local and cloud
inference.

Email content sent to Gemini is processed by an external
cloud provider.

n8n execution history may retain email content and
intermediate model responses.

PostgreSQL stores email metadata, processing results
and action records.

Telegram notifications may contain recruitment-related
information.

Operators should configure appropriate data retention,
access controls and notification destinations.

The repository benchmark uses synthetic emails.

## 13. Known Security Limitations

- Pattern-based injection detection can be bypassed.
- Evidence matching does not prove semantic correctness.
- Model agreement does not guarantee correct predictions.
- A manipulated valid primary response can influence
  positive action authorization.
- Database bootstrap privileges exceed least privilege.
- Dashboard read access is not limited to individual
  non-sensitive columns.
- External operations and database updates are not
  atomically coordinated.
- Action completion functions lack expected-attempt
  checks against stale execution updates.
- Duplicate detection does not recover every interrupted
  email processing sequence.
- Monitoring depends on the availability of n8n.
- Container dependencies have not undergone a comprehensive
  vulnerability assessment.
- No independent penetration test has been conducted.

## 14. Recommended Future Improvements

Potential improvements include:

- More diverse multilingual adversarial evaluation.
- Stronger semantic validation.
- Restricted application database roles.
- Dedicated dashboard reporting views.
- Attempt-aware action completion.
- Recovery of interrupted email processing.
- Dependency and container vulnerability scanning.
- Immutable dependency and action references.
- Independent security assessment.

These improvements are outside the current release scope.

## 15. Reporting Security Issues

Avoid publishing active credentials, personal email
content or sensitive deployment information in public
GitHub issues.

Report security concerns privately to the repository
maintainer.

Include sufficient information to reproduce the issue
using synthetic or redacted data whenever possible.
