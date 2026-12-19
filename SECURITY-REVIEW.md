# Security review findings

This note records the focused upload-security review completed during the
current readiness work. It is not a certification or a claim that the full
application has been exhaustively audited.

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🟡 MEDIUM | backend/app/routers/pdf.py | 61-67 | PDF uploads previously had no application read-size bound, allowing large authenticated uploads to consume excessive processing memory. The route now reads at most 25 MiB plus one byte and rejects larger files. The ASGI multipart parser may spool request data before this route runs, so a request-body limit at the reverse proxy or hosting layer is still required. | 9/10 |

## Verification

- Backend regression coverage rejects oversized uploads before PDF processing.
- The frontend rejects files over 25 MiB and does not display raw backend
  diagnostics for upload errors.
- The complete backend suite and frontend tests, lint, and production build
  passed for this change.

## Remaining limitations

- Configure and verify an ingress/request-body limit in the deployment
  environment; the application-level check alone does not bound multipart
  spooling before route execution.
- Live Clerk, Gemini, and Pinecone authentication/provider behavior has not
  been verified against production credentials.
- This focused review does not replace a deployment-specific security review,
  including rate limiting, infrastructure limits, and operational monitoring.
