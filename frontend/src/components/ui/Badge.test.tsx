import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Badge } from "./Badge";
import type { TicketPriority, TicketStatus } from "../../api/client";

describe("Badge", () => {
  const statuses: TicketStatus[] = [
    "open",
    "pending_approval",
    "in_progress",
    "on_hold",
    "done",
    "rejected",
  ];

  const priorities: TicketPriority[] = ["low", "medium", "high", "critical"];

  it.each(statuses)("renders status badge for '%s' with label and icon", (status) => {
    const { container } = render(<Badge kind="status" value={status} />);
    const badge = screen.getByRole("status");
    expect(badge).toBeInTheDocument();
    // Human label text must be present (case-insensitive or human-readable format)
    expect(badge.textContent?.toLowerCase()).toContain(status.replace("_", " "));
    // SVG icon must be rendered so color is not the only signal
    expect(container.querySelector("svg")).toBeInTheDocument();
  });

  it.each(priorities)("renders priority badge for '%s' with label and icon", (priority) => {
    const { container } = render(<Badge kind="priority" value={priority} />);
    const badge = screen.getByRole("status");
    expect(badge).toBeInTheDocument();
    expect(badge.textContent?.toLowerCase()).toContain(priority);
    expect(container.querySelector("svg")).toBeInTheDocument();
  });

  it("renders unknown status value as a neutral badge without crashing", () => {
    const { container } = render(<Badge kind="status" value="archived_future" />);
    const badge = screen.getByRole("status");
    expect(badge).toBeInTheDocument();
    expect(badge.textContent).toContain("archived_future");
    expect(container.querySelector("svg")).toBeInTheDocument();
  });

  it("renders unknown priority value as a neutral badge without crashing", () => {
    const { container } = render(<Badge kind="priority" value="urgent" />);
    const badge = screen.getByRole("status");
    expect(badge).toBeInTheDocument();
    expect(badge.textContent).toContain("urgent");
    expect(container.querySelector("svg")).toBeInTheDocument();
  });
});
