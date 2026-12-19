# ResearchMind AI

ResearchMind AI is a web application for uploading research-paper PDFs,
reviewing extracted text and AI-generated analysis, and asking questions
against retrieved paper passages. The application uses Clerk for
authentication, Gemini for AI and embeddings, and Pinecone for vector search.
These external services must be configured; the repository does not include
credentials or live-service fixtures.

## Current capabilities

- Upload, store, download, and delete PDF papers.
- Limit uploaded PDFs to 25 MiB per file.
- Extract PDF text and basic metadata with PyMuPDF.
- Generate summaries, research-gap analysis, literature context, and
  recommendations with Gemini.
- Chat with a single paper and view retrieved passages.
- API support for semantic search across a user-selected set of up to 20 owned
  papers.
- API support for questions across selected papers, using retrieved passages
  and returning source references.
- API support for evidence-based comparisons of two to five selected papers.
- API support for downloading a paper's stored analysis as Markdown.
- API support for extracting a bibliography section and formatting source-backed
  citations in APA, MLA, IEEE, or Chicago style.
- Protect API routes with Clerk JWT verification through Clerk's JWKS endpoint.

- The research workspace exposes semantic search, multi-paper question
  answering, and paper comparison.
- The paper workspace exposes Markdown analysis export and citation
  formatting, alongside single-paper chat and generated analysis.

Semantic search and multi-paper question answering require a configured Gemini
API key and a Pinecone index containing the papers' embeddings. Analysis, chat,
comparison, and citation formatting require Gemini. Missing or unavailable
providers do not generate synthetic AI content.

## Architecture

```text
frontend/  Next.js App Router, React, Clerk
backend/   FastAPI, SQLAlchemy, Clerk JWT/JWKS, Gemini, Pinecone
```

The API stores PDF bytes in the configured relational database. Vector
embeddings are stored in per-paper Pinecone namespaces. The root route returns
a service health response, and `/health` performs a database connectivity
probe. Interactive API documentation is enabled only outside production.

## Local setup

Use Node.js 20.9 or later and Python 3.10 or later.

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Set the Clerk values in `backend/.env` using the same Clerk instance:

- `CLERK_SECRET_KEY`: Clerk Backend API secret key.
- `CLERK_JWT_ISSUER`: exact `iss` claim from a session token issued by that
  instance.
- `CLERK_JWT_AUDIENCE`: audience configured in the Clerk session token.
- `CLERK_API_URL`: keep `https://api.clerk.com/v1`.

The Clerk Dashboard setup and JWT requirements are described in
[`backend/README.md`](backend/README.md). For local AI features, also configure
`GEMINI_API_KEY`, `PINECONE_API_KEY`, and `PINECONE_INDEX_NAME`. The default
database is a local SQLite file; set `DATABASE_URL` to use PostgreSQL.

The example `.env` binds the server to loopback and enables development mode.
In development, unauthenticated API access is limited to loopback clients.
Production authentication fails closed and requires valid Clerk configuration.
Never commit `.env` files or place secret keys in frontend `NEXT_PUBLIC_*`
variables.

### Frontend

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Configure `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` and `CLERK_SECRET_KEY` from the
same Clerk instance. Set `NEXT_PUBLIC_API_URL` to the backend origin (for local
development, `http://localhost:8000`). The Clerk secret key must remain
server-side and must never use a `NEXT_PUBLIC_` prefix.

## Verification

Run the backend tests:

```powershell
cd backend
python -m unittest discover -s tests -v
```

Run frontend checks:

```powershell
cd frontend
npm test
npm run lint
npm run build
npm audit --audit-level=moderate
```

Tests use generated JWTs, mocks, and local component tests. They do not prove
that a live Clerk, Gemini, or Pinecone configuration is valid.

## Operational limitations

- Database setup uses SQLAlchemy `create_all`; no schema-migration framework
  is configured.
- PDF analysis and vector indexing use in-process FastAPI background tasks,
  without durable queues, persisted job status, or retries after a process
  restart.
- PDFs are stored as database binary data. Plan database capacity and backups
  accordingly.
- Paper and chat list endpoints are not paginated.
- No request rate-limiting layer is configured.
- The health endpoint checks database connectivity, not the availability of
  optional AI or vector providers.
- Multi-paper search is limited to the selected 20 owned papers per request.
- Provider behavior and real Clerk authentication have not been verified
  against user-supplied live credentials.
- Citation formatting is generated by Gemini from text under a recognized
  References/Bibliography/Works Cited heading. Formatting is not validated
  against an external bibliographic database and should be reviewed before use.

These constraints should be addressed and tested against the intended hosting
environment before a production deployment.

## Contributing and security

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for development and pull-request
guidance, and [`SECURITY.md`](SECURITY.md) for reporting security concerns.
The project is licensed under the Apache License 2.0; see [`LICENSE`](LICENSE).
