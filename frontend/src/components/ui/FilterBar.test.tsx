import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { FilterBar } from "./FilterBar";

describe("FilterBar", () => {
  it("renders trigger with active-count badge and toggles panel on click", async () => {
    render(
      <FilterBar activeCount={2} onClearAll={() => {}}>
        <div>Filter Content</div>
      </FilterBar>
    );

    const trigger = screen.getByRole("button", { name: /filters/i });
    expect(trigger).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();

    // Content visible when expanded
    expect(screen.getByText("Filter Content")).toBeInTheDocument();

    // Click trigger collapses panel
    await userEvent.click(trigger);
    expect(screen.queryByText("Filter Content")).not.toBeInTheDocument();
  });

  it("calls onClearAll when 'Clear all' button is clicked", async () => {
    const handleClear = vi.fn();
    render(
      <FilterBar activeCount={3} onClearAll={handleClear}>
        <div>Filter Content</div>
      </FilterBar>
    );

    const clearBtn = screen.getByRole("button", { name: /clear all/i });
    expect(clearBtn).toBeInTheDocument();

    await userEvent.click(clearBtn);
    expect(handleClear).toHaveBeenCalledTimes(1);
  });

  it("does not show 'Clear all' when activeCount is 0", () => {
    render(
      <FilterBar activeCount={0} onClearAll={() => {}}>
        <div>Filter Content</div>
      </FilterBar>
    );
    expect(screen.queryByRole("button", { name: /clear all/i })).not.toBeInTheDocument();
  });
});
