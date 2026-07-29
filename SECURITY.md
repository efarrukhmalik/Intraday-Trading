# Security Policy

## Supported Versions

The public repository supports the current `main` branch.

## Reporting A Vulnerability

Please open a GitHub issue for non-sensitive bugs. For security-sensitive reports, use GitHub private vulnerability reporting if it is enabled on the repository.

Do not post secrets, API keys, broker credentials, private account details, or private market-data exports in public issues.

## Scope

This app is a local planning and research tool. It should not contain:

- broker login flows
- live order submission
- automated live trading
- committed secrets
- proprietary market-data redistribution

If a future contribution adds external credentials for a licensed market-data connector, credentials must remain outside source control through environment variables or a private local config file.
