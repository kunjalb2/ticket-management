/// <reference types="vite/client" />

// Feature 010: typed frontend environment (contracts/frontend-env.md).
// Both keys are optional — unset reproduces the pre-010 same-origin /
// localhost:8000 behavior. `VITE_`-prefix is required for app-code access.
interface ImportMetaEnv {
  /** Base URL for API calls in app code; empty/undefined = same-origin. */
  readonly VITE_API_BASE_URL?: string;
  /** Dev-server /api proxy target; dev only, read in vite.config.ts. */
  readonly VITE_API_PROXY_TARGET?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
