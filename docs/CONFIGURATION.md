
# Configuration Guide

Complete the installation described in INSTALLATION.md
before configuring external services.

All imported workflows must remain inactive until their
credentials, identifiers and dependencies are configured.

## 1. Configuration Overview

| Service | Configuration required |
|---|---|
| PostgreSQL | Application database credentials |
| Gmail | OAuth 2.0 credentials |
| Gemini | Google AI Studio API key |
| DeepSeek | Ollama endpoint and installed model |
| Telegram | Bot token and destination chat ID |
| Gmail labels | Account-specific label identifiers |

Credentials should be stored in n8n's credential management
system rather than embedded directly in workflow code.

## 2. PostgreSQL

Create a PostgreSQL credential in n8n using the following
connection parameters:

| Field | Value |
|---|---|
| Host | postgres |
| Port | 5432 |
| Database | hireflow |
| User | hireflow_app |
| Password | Generated POSTGRES_PASSWORD |

The generated password is stored locally in postgres.env.

The hostname postgres refers to the PostgreSQL service
inside the Docker Compose network.

Do not use localhost as the database hostname inside
the n8n container.

Assign this credential to the PostgreSQL nodes in the
imported workflows.

The dashboard uses a separate restricted database account,
hireflow_dashboard, configured automatically by the
environment setup and database initialization scripts.

Do not use the dashboard account for workflow database
operations because it does not have the required write
permissions.

The default application database account is the PostgreSQL
bootstrap administrator. A dedicated restricted workflow
role is recommended before production deployment.

## 3. Gmail OAuth 2.0

### Google Cloud Configuration

1. Create or select a Google Cloud project.
2. Enable the Gmail API.
3. Configure the OAuth consent screen.
4. Add authorized test users if required.
5. Create an OAuth client suitable for the n8n callback.

Use the OAuth redirect URL displayed by n8n when configuring
the credential.

For the default local installation, it is expected to be:

    http://localhost:5679/rest/oauth2-credential/callback

The exact URI must match the value displayed by n8n.

### n8n Configuration

Create a Gmail OAuth2 credential using the generated
client ID and client secret.

Connect the intended Gmail account.

Assign the credential to:

- Gmail Trigger
- Gmail labeling nodes in Email Processing
- Gmail labeling nodes in Action Recovery

Review the requested OAuth permissions before authorizing
access to the account.

Use a dedicated test Gmail account during initial testing.

OAuth applications operating in testing mode may require
periodic reconnection because refresh tokens can expire.

## 4. Gmail Labels

Create four labels in the connected Gmail account.

Suggested names:

- HireFlow/Offer
- HireFlow/Interview
- HireFlow/Rejection
- HireFlow/ManualReview

Obtain the corresponding Gmail label IDs using the n8n
label selector or the Gmail API label listing operation.

Replace the following placeholders in the imported
workflows:

| Placeholder | Purpose |
|---|---|
| CONFIGURE_GMAIL_OFFER_LABEL_ID | Job offer label |
| CONFIGURE_GMAIL_INTERVIEW_LABEL_ID | Interview label |
| CONFIGURE_GMAIL_REJECTION_LABEL_ID | Rejection label |
| CONFIGURE_GMAIL_REVIEW_LABEL_ID | Manual review label |

Gmail label names and Gmail label IDs are not necessarily
the same.

The positive label nodes contain an expression that
selects the appropriate label based on the category:

```javascript
={{ [
    $json.details.category === "JOB_OFFER"
        ? "CONFIGURE_GMAIL_OFFER_LABEL_ID"
        : "CONFIGURE_GMAIL_INTERVIEW_LABEL_ID"
] }}
```

Replace only the placeholder strings.

Preserve the conditional expression and its branch order.

Configure both the Email Processing and Action Recovery
workflows.

HireFlow does not automatically delete recruitment emails.

## 5. Google Gemini

Create an API key through Google AI Studio.

In n8n, create the HTTP Header Auth credential required
by the Gemini Email Classifier node.

Configure the authentication header according to the
Gemini API requirements:

    x-goog-api-key

Store the API key as the credential value.

Assign the credential to the Gemini Email Classifier
HTTP Request node.

The original evaluation used:

    gemini-3.5-flash-lite

Model availability can change. If the original model
is unavailable, select a supported replacement and
revalidate the request configuration and model behaviour.

Changing the model may affect classification accuracy,
latency and security evaluation results.

Do not assume that historical benchmark results apply
to a replacement model.

## 6. Local DeepSeek Inference

Install Ollama on the host machine.

Download the evaluated model:

```bash
ollama pull deepseek-r1:7b
```

Verify the installation:

```bash
ollama list
```

Check the local API:

```bash
curl http://localhost:11434/api/tags
```

The classifier uses the Ollama chat API.

The configured endpoint from the n8n container is:

    http://host.docker.internal:11434/api/chat

Docker Compose includes a host-gateway mapping for
host.docker.internal.

The Ollama server must be reachable from the Docker
container.

Depending on the host operating system and network
configuration, additional Ollama binding or firewall
configuration may be required.

Do not expose an unauthenticated Ollama API to the
public internet.

The original local model was:

    deepseek-r1:7b

The HTTP Request node uses structured JSON output.

Preserve the response schema and validation requirements
when changing the model configuration.

## 7. Telegram

Create a Telegram bot through BotFather.

Store the generated bot token in an n8n Telegram API
credential.

Start a conversation with the bot or configure an
appropriate destination group.

Obtain the authorized destination chat ID.

Assign the Telegram credential and replace the chat ID
placeholders in:

- Notification Service
- Action Monitoring
- Error Handler

The Telegram destination must be controlled by the
intended application operator.

Do not publish bot tokens or private chat identifiers.

## 8. Workflow Dependencies

The imported workflows reference stable public workflow IDs.

Verify the following relationships:

| Caller | Destination |
|---|---|
| Email Processing | Production Classifier |
| Email Processing | Notification Service |
| Final Benchmark | Production Classifier |

Email Processing contains two separate calls to the
Notification Service.

Verify that the Execute Sub-workflow nodes resolve to
the intended imported workflows.

Also verify that the Error Handler is assigned to:

- Email Processing
- Action Recovery
- Action Monitoring

Check that the subworkflow caller permissions allow the
required workflow relationships.

## 9. Activation and Initial Testing

Before enabling live automation:

- Configure all required credentials.
- Replace all Gmail label placeholders.
- Replace all Telegram destination placeholders.
- Verify subworkflow references.
- Verify error workflow assignments.
- Confirm database connectivity.
- Confirm both AI providers are reachable.

Save the configured workflows and publish the required
versions according to the n8n interface.

Test the classifier using synthetic emails first.

Verify the notification service using a controlled
destination.

Then test Email Processing with a dedicated test account.

Confirm that the expected Gmail labels, notifications
and database records are produced.

Enable scheduled Action Recovery and Action Monitoring
only after verifying their configuration.

The Final Benchmark workflow is intended for controlled
evaluation rather than continuous production execution.

## 10. Privacy Considerations

Live email content is processed by the configured
Gemini cloud service.

Local DeepSeek inference does not make the entire
hybrid system local-only.

n8n execution history may retain email content and
intermediate processing results.

Configure execution data retention according to the
privacy requirements of the deployment.

Telegram notifications may contain recruitment-related
information.

Review notification content and destination access before
processing real recruitment emails.

Never publish configured workflow exports without
reviewing them for personal information and secrets.
