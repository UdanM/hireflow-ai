
# Changelog

All notable changes to HireFlow AI are documented in this file.

This project follows Semantic Versioning.

## [1.0.0] - Initial release

### Added

- Automated recruitment email processing using n8n.
- Hybrid email classification using Google Gemini and local DeepSeek.
- Structured AI response validation and evidence verification.
- Prompt injection detection and controlled action authorization.
- Gmail labeling and Telegram notifications.
- PostgreSQL audit logging and action attempt tracking.
- Duplicate email detection.
- Action recovery, retry policies and system monitoring.
- Streamlit analytics dashboard with four pages.
- Synthetic benchmark dataset containing 50 evaluation cases.
- Docker Compose deployment configuration.
- Automated database initialization and restricted dashboard access.
- Workflow sanitization and configuration validation.
- 52 automated unit and regression tests.
- Docker integration testing and workflow import verification.
- GitHub Actions continuous integration configuration.
- Gitleaks repository secret scanning.
- Automated versioned release configuration.

### Security

- Public workflow exports exclude credential bindings.
- Account-specific Gmail labels and Telegram destinations
  are replaced with configuration placeholders.
- Workflows are distributed in an inactive state.
- Dashboard database access uses a restricted read-only role.
- Uncertain and suspicious classifications can be routed
  to manual review.
- Automated email deletion is not supported.

### Known limitations

- Gmail, Gemini and Telegram require user-provided credentials.
- Local DeepSeek inference requires an Ollama installation.
- Prompt injection detection does not guarantee protection
  against every adversarial input.
- The benchmark uses synthetic emails and does not establish
  real-world classification accuracy.
- Automated integration tests do not execute live external
  email, notification or AI inference services.
- Automatic deployment to personal installations is not supported.
