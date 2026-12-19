# Contributing

Thank you for considering a contribution to ResearchMind AI.

## Development setup

Follow the backend and frontend setup instructions in the repository
[README](README.md). Keep credentials in ignored local environment files; never
include secrets, private research PDFs, or generated user data in a change.

## Before opening a pull request

- Keep changes focused and explain user-visible or API behavior changes.
- Add or update tests for behavior changed by the pull request.
- Run the backend suite with `python -m unittest discover -s tests -v` from
  `backend`.
- Run `npm test`, `npm run lint`, and `npm run build` from `frontend` when
  frontend code is affected.
- Do not describe mocked provider tests as live Clerk, Gemini, or Pinecone
  verification.

## Pull requests

Describe the problem, the approach, and any remaining limitations. Include
test commands and their actual results. Avoid unrelated formatting changes or
generated files.
