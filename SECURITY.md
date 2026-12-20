# Security policy

The project is in development. Security fixes target the main branch. There are no supported production releases.

## Reporting

Use the repository's private vulnerability reporting option under Security if available. Otherwise, open a public issue requesting a private contact channel without disclosing any vulnerability details. Wait for a private channel before sharing a minimal reproduction, affected revision and impact. Never send live credentials, private records or production logs.

## Handling sensitive material

- Keep credentials in local environment variables or an approved secret store. The example environment file contains documentation only.
- Review staged files, notebook output, logs, test fixtures and generated artifacts before publication. Ignore rules are a convenience, not a confidentiality guarantee.
- If a secret is exposed, stop publishing, notify its owner privately and arrange immediate revocation or rotation. Review usage and coordinate any history cleanup with the owner.
- Treat dataset licenses and personal information separately from the project's MIT license. Use synthetic examples in reports.
