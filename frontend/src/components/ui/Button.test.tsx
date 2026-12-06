import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Button } from "./Button";

describe("Button", () => {
  it("renders with default secondary variant and md size", () => {
    render(<Button>Click me</Button>);
    const btn = screen.getByRole("button", { name: /click me/i });
    expect(btn).toBeInTheDocument();
    expect(btn.className).toContain("bg-white");
    expect(btn.className).toContain("border");
  });

  it("applies primary and destructive variant classes", () => {
    const { rerender } = render(<Button variant="primary">Primary</Button>);
    let btn = screen.getByRole("button", { name: /primary/i });
    expect(btn.className).toContain("bg-blue-600");
    expect(btn.className).toContain("text-white");

    rerender(<Button variant="destructive">Delete</Button>);
    btn = screen.getByRole("button", { name: /delete/i });
    expect(btn.className).toContain("bg-red-600");
    expect(btn.className).toContain("text-white");
  });

  it("applies size classes for sm and md", () => {
    const { rerender } = render(<Button size="sm">Small</Button>);
    let btn = screen.getByRole("button", { name: /small/i });
    expect(btn.className).toMatch(/text-xs|px-2/);

    rerender(<Button size="md">Medium</Button>);
    btn = screen.getByRole("button", { name: /medium/i });
    expect(btn.className).toMatch(/text-sm|px-4/);
  });

  it("includes visible focus ring classes for keyboard a11y", () => {
    render(<Button>Accessible</Button>);
    const btn = screen.getByRole("button", { name: /accessible/i });
    expect(btn.className).toMatch(/focus-visible:ring/);
  });

  it("disables button and shows spinner when loading=true", async () => {
    const handleClick = vi.fn();
    const { container } = render(
      <Button loading onClick={handleClick}>
        Saving
      </Button>
    );
    const btn = screen.getByRole("button");
    expect(btn).toBeDisabled();
    expect(container.querySelector("svg")).toBeInTheDocument();

    await userEvent.click(btn);
    expect(handleClick).not.toHaveBeenCalled();
  });
});
