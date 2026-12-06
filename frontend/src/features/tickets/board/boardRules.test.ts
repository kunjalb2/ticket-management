import { describe, expect, it } from "vitest";

import {
  ALLOWED_TARGETS,
  SUPPORT_BOARD_STATUSES,
} from "./boardRules";

/**
 * Drag-affordance map (feature 009, research D6): a typed presentation
 * constant mirroring ticket_state_machine.TRANSITIONS for the four board
 * statuses. Cosmetic affordance only — the server stays the enforcement
 * point; tests here just pin the map's shape.
 */
describe("ALLOWED_TARGETS", () => {
  it("allows open → in_progress", () => {
    expect(ALLOWED_TARGETS.open).toEqual(["in_progress"]);
  });

  it("allows in_progress → on_hold, done", () => {
    expect(ALLOWED_TARGETS.in_progress).toEqual(["on_hold", "done"]);
  });

  it("allows on_hold → in_progress, done", () => {
    expect(ALLOWED_TARGETS.on_hold).toEqual(["in_progress", "done"]);
  });

  it("treats done as terminal", () => {
    expect(ALLOWED_TARGETS.done).toEqual([]);
  });

  it("has an entry for every Support-board status", () => {
    for (const status of SUPPORT_BOARD_STATUSES) {
      expect(Array.isArray(ALLOWED_TARGETS[status])).toBe(true);
    }
    expect(SUPPORT_BOARD_STATUSES).toEqual([
      "open",
      "in_progress",
      "on_hold",
      "done",
    ]);
  });
});
