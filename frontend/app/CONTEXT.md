# frontend/app/
## Purpose
App Router workspace and shared styles.
## Contents
- `page.tsx`: authenticated chat, document browser, source drawer, and admin controls.
- `layout.tsx`: document metadata and root layout.
- `styles.css`: responsive workspace layout and typography.
- `api/`: same-origin session proxy; see [context](api/CONTEXT.md).
## Key decisions and conventions
The browser uses an HttpOnly session cookie; the proxy adds a bearer token when calling FastAPI.
## Dependencies
Next.js loads this route and CSS from `frontend/`.
## Change log
- 2026-12-11 | codex/m3-auth-ui | Built authenticated workspace, source viewer, and admin UI | page.tsx, styles.css, api/route.ts
- 2026-12-01 | main/phase2 | Documented App Router files | CONTEXT.md
- 2026-11-30 | m1-ingestion | Added placeholder page, layout, and styles | page.tsx, layout.tsx, styles.css
