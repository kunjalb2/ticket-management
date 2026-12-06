import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * Feature 010 / SC-005: the committed frontend template documents exactly
 * the frontend environment keys (contracts/frontend-env.md) — no drift in
 * either direction.
 */
describe("frontend/.env.example key parity", () => {
  // vitest's root (and CWD) is the frontend/ directory (vite.config.ts).
  const TEMPLATE_PATH = resolve(".env.example");
  const EXPECTED_KEYS = ["VITE_API_BASE_URL", "VITE_API_PROXY_TARGET"];

  it("exists and lists exactly the supported keys", () => {
    const content = readFileSync(TEMPLATE_PATH, "utf-8");
    const listed = content
      .split("\n")
      .filter((line) => line.includes("=") && !line.trim().startsWith("#"))
      .map((line) => line.split("=", 1)[0].trim());
    expect(listed).toEqual(EXPECTED_KEYS);
  });

  it("contains no credential-shaped values", () => {
    const content = readFileSync(TEMPLATE_PATH, "utf-8");
    expect(content).not.toMatch(/sk-[A-Za-z0-9_-]{20,}/);
  });
});
