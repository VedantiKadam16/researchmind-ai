# Security policy

## Reporting a vulnerability

Please do not report exploitable vulnerabilities, credentials, or private
research data in a public issue. Use
[GitHub private vulnerability reporting](https://github.com/VedantiKadam16/researchmind-ai/security/advisories/new)
if it is enabled for this repository. If it is unavailable, contact the
repository maintainers privately through their GitHub profiles.

Include the affected component, impact, and concise reproduction details. Do
not include real API keys, JWTs, or private user documents.

## Deployment notes

Production API authentication requires a correctly configured Clerk instance
and fails closed when configuration or JWKS verification is unavailable. The
development-only no-token identity is restricted to loopback requests. Do not
expose development mode as a public deployment configuration.

Automated tests use generated tokens and mocked external providers; they do
not establish that a live Clerk, Gemini, or Pinecone deployment is secure.
