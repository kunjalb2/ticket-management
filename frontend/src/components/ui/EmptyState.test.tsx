import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { FolderOpen } from "lucide-react";
import { describe, expect, it, vi } from "vitest";
import { EmptyState } from "./EmptyState";

describe("EmptyState", () => {
  it("renders title, message, and icon", () => {
    const { container } = render(
      <EmptyState
        icon={FolderOpen}
        title="No items found"
        message="Get started by creating your first item."
      />
    );
    expect(screen.getByText("No items found")).toBeInTheDocument();
    expect(
      screen.getByText("Get started by creating your first item.")
    ).toBeInTheDocument();
    expect(container.querySelector("svg")).toBeInTheDocument();
  });

  it("renders action button and triggers callback when clicked", async () => {
    const handleAction = vi.fn();
    render(
      <EmptyState
        icon={FolderOpen}
        title="No teams"
        action={{ label: "New Team", onClick: handleAction }}
      />
    );

    const actionBtn = screen.getByRole("button", { name: /new team/i });
    expect(actionBtn).toBeInTheDocument();

    await userEvent.click(actionBtn);
    expect(handleAction).toHaveBeenCalledTimes(1);
  });
});
