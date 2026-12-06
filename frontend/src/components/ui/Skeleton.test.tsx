import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Skeleton, SkeletonCards, SkeletonTable } from "./Skeleton";

describe("Skeleton", () => {
  it("renders with animation and placeholder classes", () => {
    const { container } = render(<Skeleton className="h-6 w-32" />);
    const el = container.firstChild as HTMLElement;
    expect(el).toHaveClass("animate-pulse");
    expect(el).toHaveClass("bg-gray-200");
  });

  it("renders SkeletonTable with correct number of placeholder rows", () => {
    const { container } = render(<SkeletonTable rows={4} columns={3} />);
    const status = screen.getByRole("status");
    expect(status).toHaveAttribute("aria-busy", "true");
    const rows = container.querySelectorAll("tbody tr");
    expect(rows).toHaveLength(4);
  });

  it("renders SkeletonCards with correct number of cards", () => {
    const { container } = render(<SkeletonCards count={3} />);
    const cards = container.querySelectorAll("[data-testid='skeleton-card']");
    expect(cards).toHaveLength(3);
  });
});
