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
import { TeamFormModal } from "./TeamFormModal";

function TestTriggerHarness() {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button data-testid="open-modal-trigger" onClick={() => setOpen(true)}>
        Open Modal
      </button>
      <TeamFormModal open={open} onClose={() => setOpen(false)} />
    </div>
  );
}

describe("TeamFormModal Keyboard & Accessibility (US8)", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("completes full Tab cycle across every control and wraps", async () => {
    const user = userEvent.setup();
    renderWithRouter(<TeamFormModal open={true} onClose={() => {}} />);

    const closeBtn = screen.getByLabelText(/close/i);
    const nameInput = screen.getByLabelText("Team name");
    const descInput = screen.getByLabelText("Description");
    const cancelBtn = screen.getByRole("button", { name: "Cancel" });
    const submitBtn = screen.getByRole("button", { name: "Create" });

    // Focus starts at close button
    expect(document.activeElement).toBe(closeBtn);

    await user.tab();
    expect(document.activeElement).toBe(nameInput);

    await user.tab();
    expect(document.activeElement).toBe(descInput);

    await user.tab();
    expect(document.activeElement).toBe(cancelBtn);

    await user.tab();
    expect(document.activeElement).toBe(submitBtn);

    // Tab wraps back to close button
    await user.tab();
    expect(document.activeElement).toBe(closeBtn);
  });

  it("submits keyboard-only via Enter key", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: { id: 10, name: "SRE", is_active: true } });
    const onClose = vi.fn();

    renderWithRouter(<TeamFormModal open={true} onClose={onClose} />);

    const nameInput = screen.getByLabelText("Team name");
    await user.click(nameInput);
    await user.type(nameInput, "SRE{Enter}");

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/teams", {
        body: { name: "SRE", description: null },
      });
    });
    expect(onClose).toHaveBeenCalled();
  });

  it("cancels without submitting when Escape is pressed", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    renderWithRouter(<TeamFormModal open={true} onClose={onClose} />);
    const nameInput = screen.getByLabelText("Team name");
    await user.type(nameInput, "Draft Name");

    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalled();
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("restores focus to trigger button when modal closes", async () => {
    const user = userEvent.setup();
    renderWithRouter(<TestTriggerHarness />);

    const trigger = screen.getByTestId("open-modal-trigger");
    trigger.focus();
    expect(document.activeElement).toBe(trigger);

    await user.click(trigger);
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(document.activeElement).toBe(trigger);
  });
});
