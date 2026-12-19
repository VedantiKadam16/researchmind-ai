# Backend configuration

For local development, copy `.env.example` to `.env` in this directory. The
development-only authentication bypass accepts unauthenticated requests only
from loopback clients; the example binds the API to `127.0.0.1`. Do not expose
the development server to a network, commit `.env`, or put real credentials
in the example file.

For production, set `FLASK_ENV=production` and configure `CLERK_SECRET_KEY`,
`CLERK_JWT_ISSUER`, and `CLERK_JWT_AUDIENCE` from the same Clerk instance. Use
the exact issuer from the instance's session JWT and the audience configured
in the session token. The backend intentionally supplies no guessed defaults.
`CLERK_API_URL` is the Clerk Backend API base URL and must be
`https://api.clerk.com/v1`; it is not the token issuer. Production
authentication returns HTTP 503 until all required values are present and
valid.

In the Clerk Dashboard, select the correct instance, open **Sessions** →
**Customize session token**, and add an `aud` claim matching
`CLERK_JWT_AUDIENCE`, then save. Obtain `CLERK_JWT_ISSUER` from the `iss` claim
of a session token issued by that instance. Obtain `CLERK_SECRET_KEY` from its
**API Keys** page and store it only in deployment environment configuration.
The backend retrieves the instance JWKS from the Clerk Backend API's
`GET {CLERK_API_URL}/jwks` endpoint using that secret key; no JWKS URL or public
key is hardcoded.

The verifier uses the HTTPS JWKS signing keys, caches the key set for five
minutes, and refreshes once when a token references an unknown `kid`. If JWKS
retrieval fails, authentication fails closed with HTTP 503; there is no
static-key or development-user fallback in production.

Run the backend tests from this directory with:

```powershell
python -m unittest discover -s tests -v
```

## Backend operation

The database engine and schema initialization are managed by the FastAPI
lifespan. `create_all` creates missing tables but does not migrate existing
schemas; there is no migration framework configured yet.

Set `CORS_ORIGINS` to a comma-separated list of allowed browser origins. If
unset, the previous localhost and `researchmind.ai` origins remain enabled.

Paper analysis and vector indexing use in-process FastAPI background tasks.
They are not durable across process restarts and do not have a retry queue or
persisted job status. PDF files are stored in the database as binary data, and
uploads are limited to 25 MiB per file. The current list endpoints do not
paginate results. These are operational limits to account for before scaling
beyond a single-process deployment.
