/// <reference types="vitest" />
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Feature 010: the dev proxy target comes from the frontend environment
// file (VITE_API_PROXY_TARGET, contracts/frontend-env.md). Unset keeps the
// historical default, so local behavior is unchanged.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "VITE_");
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        // Same-origin API calls in dev; avoids CORS entirely.
        "/api": env.VITE_API_PROXY_TARGET || "http://localhost:8000",
      },
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["src/test-setup.ts"],
    },
  };
});
