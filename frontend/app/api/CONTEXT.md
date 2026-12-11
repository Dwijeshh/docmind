# frontend/app/api/
## Purpose
Same-origin Next.js proxy for DocMind API requests and session cookies.
## Contents
- `route.ts`: forwards allowed backend paths and keeps the bearer token in an HTTP-only cookie.
## Key decisions and conventions
The browser calls this route; only the server forwards the bearer token. Login sets the cookie, logout clears it.
## Dependencies
Next.js route handler calls the FastAPI service via `BACKEND_URL`.
## Change log
- 2026-12-11 | codex/m3-auth-ui | Added authenticated API proxy for the chat workspace | route.ts
