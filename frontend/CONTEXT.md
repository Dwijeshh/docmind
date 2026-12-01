# frontend/
## Purpose
Next.js TypeScript placeholder and its container build.
## Contents
- `Dockerfile`: production Next.js image.
- `package.json`, `package-lock.json`: scripts and pinned dependency tree.
- `tsconfig.json`, `next-env.d.ts`: TypeScript and Next.js configuration.
- `app/`: route and styles; see [context](app/CONTEXT.md).
## Key decisions and conventions
M1 shows a placeholder; chat UI and source panel are M3 work. CI runs typecheck and production build.
## Dependencies
Uses Next.js, React, and TypeScript; Compose builds and serves the image.
## Change log
- 2026-12-01 | main/phase2 | Documented frontend layout | CONTEXT.md
- 2026-11-30 | m1-ingestion | Added placeholder app and container build | Dockerfile, package.json, package-lock.json, tsconfig.json, next-env.d.ts
