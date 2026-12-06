# Contract: Frontend Environment File (`frontend/.env`)

**Consumed by**: Vite at dev-server start / build time. Values are
statically inlined into the bundle (FR-012: fixed at build/start time;
changing a value requires a restart/rebuild). Never served per-request;
independent of the backend's env file.

## Keys

| Key | Consumer | Type | Default | Meaning |
|---|---|---|---|---|
| `VITE_API_BASE_URL` | `src/api/client.ts` (`createClient` `baseUrl`) | string; URL or empty | `""` (same-origin) | Base URL for API calls |
| `VITE_API_PROXY_TARGET` | `vite.config.ts` (`loadEnv`) | string URL | `http://localhost:8000` | Dev-server proxy target for `/api` |

Only `VITE_`-prefixed variables reach application code (Vite rule);
everything else in the file is available solely to `vite.config.ts` /
tooling.

## Typing (normative — Constitution II)

Both keys MUST be declared on `ImportMetaEnv` in `src/vite-env.d.ts` as
`string | undefined`. Application code reads them only through the typed
`import.meta.env` surface — no `any`, no untyped `(import.meta.env as …)`
casts, no `process.env` in browser code.

## Defaults preserve current behavior

- `VITE_API_BASE_URL` unset ⇒ `""` ⇒ same-origin relative calls, exactly as
  today (`createClient<paths>({ credentials: "include" })` with no
  `baseUrl`).
- `VITE_API_PROXY_TARGET` unset ⇒ `http://localhost:8000`, exactly as today
  (`vite.config.ts` proxy).

## Committed companion

- `frontend/.env.example` — both keys with placeholder values and comments
  (FR-005). `frontend/.env` itself is git-ignored (FR-005; ignore-rule
  negations per research D4).
