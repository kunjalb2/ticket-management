import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  PATCH: vi.fn(),
  DELETE: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import { renderWithRouter } from "../../test-utils";
import { CategoryFormModal } from "./CategoryFormModal";

function CategoryModalTriggerHarness() {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button data-testid="open-category-modal" onClick={() => setOpen(true)}>
        Open Category Modal
      </button>
      <CategoryFormModal open={open} onClose={() => setOpen(false)} />
    </div>
  );
}

describe("CategoryFormModal Keyboard & Accessibility (US8)", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("completes full Tab cycle through all controls and wraps", async () => {
    const user = userEvent.setup();
    renderWithRouter(<CategoryFormModal open={true} onClose={() => {}} />);

    const closeBtn = screen.getByLabelText(/close/i);
    const nameInput = screen.getByLabelText("Category name");
    const descInput = screen.getByLabelText("Description");
    const approvalCheckbox = screen.getByLabelText("Needs approval");
    const cancelBtn = screen.getByRole("button", { name: "Cancel" });
    const submitBtn = screen.getByRole("button", { name: "Create" });

    expect(document.activeElement).toBe(closeBtn);

    await user.tab();
    expect(document.activeElement).toBe(nameInput);

    await user.tab();
    expect(document.activeElement).toBe(descInput);

    await user.tab();
    expect(document.activeElement).toBe(approvalCheckbox);

    await user.tab();
    expect(document.activeElement).toBe(cancelBtn);

    await user.tab();
    expect(document.activeElement).toBe(submitBtn);

    // Tab wraps
    await user.tab();
    expect(document.activeElement).toBe(closeBtn);
  });

  it("submits keyboard-only with checkbox toggled via Space", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      data: { id: 3, name: "Database", needs_approval: true, is_active: true },
    });
    const onClose = vi.fn();

    renderWithRouter(<CategoryFormModal open={true} onClose={onClose} />);

    await user.click(screen.getByLabelText("Category name"));
    await user.type(screen.getByLabelText("Category name"), "Database");
    await user.tab(); // desc
    await user.tab(); // checkbox
    await user.keyboard(" "); // toggle checkbox via Space
    await user.tab(); // cancel
    await user.tab(); // submit
    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/categories", {
        body: {
          name: "Database",
          description: null,
          needs_approval: true,
        },
      });
    });
    expect(onClose).toHaveBeenCalled();
  });

  it("cancels without submitting on Escape", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    renderWithRouter(<CategoryFormModal open={true} onClose={onClose} />);
    await user.type(screen.getByLabelText("Category name"), "Draft Category");
    await user.keyboard("{Escape}");

    expect(onClose).toHaveBeenCalled();
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("restores focus to trigger on close", async () => {
    const user = userEvent.setup();
    renderWithRouter(<CategoryModalTriggerHarness />);

    const trigger = screen.getByTestId("open-category-modal");
    trigger.focus();
    await user.click(trigger);
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(document.activeElement).toBe(trigger);
  });
});
