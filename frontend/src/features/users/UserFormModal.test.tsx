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
import { UserFormModal } from "./UserFormModal";

function UserModalTriggerHarness() {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button data-testid="open-user-modal" onClick={() => setOpen(true)}>
        Open User Modal
      </button>
      <UserFormModal open={open} onClose={() => setOpen(false)} />
    </div>
  );
}

describe("UserFormModal Keyboard & Accessibility (US8)", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/teams") {
        return { data: [{ id: 1, name: "Support" }] };
      }
      return { data: [] };
    });
  });

  it("completes full Tab cycle through all controls and wraps", async () => {
    const user = userEvent.setup();
    renderWithRouter(<UserFormModal open={true} onClose={() => {}} />);

    const closeBtn = screen.getByLabelText(/close/i);
    const fullNameInput = screen.getByLabelText("Full name");
    const emailInput = screen.getByLabelText("Email");
    const passwordInput = screen.getByLabelText("Password");
    const roleSelect = screen.getByLabelText("Role");
    const teamSelect = await screen.findByLabelText("Team");
    const cancelBtn = screen.getByRole("button", { name: "Cancel" });
    const submitBtn = screen.getByRole("button", { name: "Create" });

    expect(document.activeElement).toBe(closeBtn);

    await user.tab();
    expect(document.activeElement).toBe(fullNameInput);

    await user.tab();
    expect(document.activeElement).toBe(emailInput);

    await user.tab();
    expect(document.activeElement).toBe(passwordInput);

    await user.tab();
    expect(document.activeElement).toBe(roleSelect);

    await user.tab();
    expect(document.activeElement).toBe(teamSelect);

    await user.tab();
    expect(document.activeElement).toBe(cancelBtn);

    await user.tab();
    expect(document.activeElement).toBe(submitBtn);

    // Tab wraps
    await user.tab();
    expect(document.activeElement).toBe(closeBtn);
  });

  it("submits keyboard-only", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      data: {
        id: 20,
        full_name: "John Doe",
        email: "john@example.com",
        role: "team_member",
        is_active: true,
      },
    });
    const onClose = vi.fn();

    renderWithRouter(<UserFormModal open={true} onClose={onClose} />);
    await screen.findByLabelText("Team");

    await user.click(screen.getByLabelText("Full name"));
    await user.type(screen.getByLabelText("Full name"), "John Doe");
    await user.tab();
    await user.type(screen.getByLabelText("Email"), "john@example.com");
    await user.tab();
    await user.type(screen.getByLabelText("Password"), "secret12345");
    await user.tab(); // role
    await user.tab(); // team
    await user.selectOptions(screen.getByLabelText("Team"), "1");
    await user.tab(); // cancel
    await user.tab(); // submit
    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/users", {
        body: {
          full_name: "John Doe",
          email: "john@example.com",
          password: "secret12345",
          role: "team_member",
          team_id: 1,
        },
      });
    });
    expect(onClose).toHaveBeenCalled();
  });

  it("cancels without submitting on Escape", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();

    renderWithRouter(<UserFormModal open={true} onClose={onClose} />);
    await user.type(screen.getByLabelText("Full name"), "Draft User");
    await user.keyboard("{Escape}");

    expect(onClose).toHaveBeenCalled();
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("restores focus to trigger on close", async () => {
    const user = userEvent.setup();
    renderWithRouter(<UserModalTriggerHarness />);

    const trigger = screen.getByTestId("open-user-modal");
    trigger.focus();
    await user.click(trigger);
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(document.activeElement).toBe(trigger);
  });
});
