import { afterEach, describe, expect, it, vi } from "vitest";

import { getApiBaseUrl } from "./client";

/**
 * Feature 010: the frontend API base URL comes from the typed Vite env
 * (frontend/.env, contracts/frontend-env.md). Default is "" (same-origin),
 * which reproduces the pre-010 behavior exactly.
 */
describe("getApiBaseUrl", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("defaults to same-origin (empty string) when unset", () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    expect(getApiBaseUrl()).toBe("");
  });

  it("returns the configured base URL when set", () => {
    vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000");
    expect(getApiBaseUrl()).toBe("http://localhost:8000");
  });

  it("treats undefined as same-origin", () => {
    vi.stubEnv("VITE_API_BASE_URL", undefined);
    expect(getApiBaseUrl()).toBe("");
  });
});
