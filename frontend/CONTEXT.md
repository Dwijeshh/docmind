# frontend/
## Purpose
Next.js TypeScript workspace and its container build.
## Contents
- `Dockerfile`: production Next.js image.
- `package.json`, `package-lock.json`: scripts and pinned dependency tree.
- `tsconfig.json`, `next-env.d.ts`: TypeScript and Next.js configuration.
- `app/`: workspace, API proxy, and styles; see [context](app/CONTEXT.md).
## Key decisions and conventions
M3 adds the chat, source, document, and administration UI. CI runs typecheck and production build.
## Dependencies
Uses Next.js, React, and TypeScript; Compose builds and serves the image.
## Change log
- 2026-12-11 | codex/m3-auth-ui | Replaced placeholder with local authenticated workspace | app/page.tsx, app/styles.css, app/api/route.ts
- 2026-12-01 | main/phase2 | Documented frontend layout | CONTEXT.md
- 2026-11-30 | m1-ingestion | Added placeholder app and container build | Dockerfile, package.json, package-lock.json, tsconfig.json, next-env.d.ts
