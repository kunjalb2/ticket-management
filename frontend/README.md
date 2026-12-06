# Frontend

React 18 + TypeScript (strict) + Vite + Tailwind CSS + TanStack Query.

## Layout

- `src/api/` — OpenAPI-generated types (`schema.d.ts`) + typed `openapi-fetch` client
- `src/auth/` — session context, login page, role display
- `src/features/teams|users|roster|skill-profile/` — feature screens + tests
- Server state is managed exclusively with TanStack Query; ad-hoc fetch
  effects are not used.

## Commands

```bash
npm install
npm run generate-api   # regenerate types from backend /openapi.json
npm run dev            # http://localhost:5173 (proxies /api to :8000)
npm run test           # vitest
npx tsc --noEmit       # strict type gate
```

Client-side tab hiding is convenience only — the server enforces every
permission (FR-012).
