import { describe, expect, it } from "vitest";
import {
  formatHours,
  formatCount,
  formatPercent,
  formatDate,
} from "./format";

describe("format utilities (data-model §5)", () => {
  describe("formatHours", () => {
    it("formats fractional numbers to ≤ 2 decimals", () => {
      expect(formatHours(1.567)).toBe("1.57");
      expect(formatHours(2.5)).toBe("2.5");
      expect(formatHours(10)).toBe("10");
    });

    it("displays '0' for values < 0.005", () => {
      expect(formatHours(0.00148148)).toBe("0");
      expect(formatHours(0.0049)).toBe("0");
      expect(formatHours(0)).toBe("0");
    });

    it("returns '—' for null, undefined, or NaN", () => {
      expect(formatHours(null)).toBe("—");
      expect(formatHours(undefined)).toBe("—");
      expect(formatHours(NaN)).toBe("—");
    });
  });

  describe("formatCount", () => {
    it("formats integer numbers", () => {
      expect(formatCount(0)).toBe("0");
      expect(formatCount(42)).toBe("42");
      expect(formatCount(1234)).toBe("1234");
    });

    it("returns '—' for null, undefined, or NaN", () => {
      expect(formatCount(null)).toBe("—");
      expect(formatCount(undefined)).toBe("—");
      expect(formatCount(NaN)).toBe("—");
    });
  });

  describe("formatPercent", () => {
    it("formats 0-1 fractions as percentage ≤ 1 decimal", () => {
      expect(formatPercent(0.254)).toBe("25.4%");
      expect(formatPercent(0.5)).toBe("50%");
      expect(formatPercent(1)).toBe("100%");
      expect(formatPercent(0)).toBe("0%");
    });

    it("returns '—' for null, undefined, or NaN", () => {
      expect(formatPercent(null)).toBe("—");
      expect(formatPercent(undefined)).toBe("—");
      expect(formatPercent(NaN)).toBe("—");
    });
  });

  describe("formatDate", () => {
    it("formats ISO datetime string", () => {
      const res = formatDate("2026-10-31T10:15:00");
      expect(res).not.toBe("—");
      expect(res.length).toBeGreaterThan(0);
    });

    it("returns '—' for null or undefined or invalid date", () => {
      expect(formatDate(null)).toBe("—");
      expect(formatDate(undefined)).toBe("—");
      expect(formatDate("not-a-date")).toBe("—");
    });
  });
});
