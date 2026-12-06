import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { useState } from "react";
import { Modal } from "./Modal";

function ModalHarness({
  initialOpen = true,
  onClose = vi.fn(),
}: {
  initialOpen?: boolean;
  onClose?: () => void;
}) {
  const [open, setOpen] = useState(initialOpen);
  const handleClose = () => {
    setOpen(false);
    onClose();
  };
  return (
    <div>
      <button data-testid="trigger-btn" onClick={() => setOpen(true)}>
        Open Modal
      </button>
      <Modal open={open} onClose={handleClose} title="Test Modal Title">
        <div>
          <input data-testid="input-1" placeholder="First input" />
          <input data-testid="input-2" placeholder="Second input" />
          <button data-testid="submit-btn">Submit</button>
        </div>
      </Modal>
    </div>
  );
}

describe("Modal Component", () => {
  it("renders with role=dialog, aria-modal=true, and aria-labelledby", () => {
    render(<ModalHarness initialOpen={true} />);
    const dialog = screen.getByRole("dialog");
    expect(dialog).toBeInTheDocument();
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAttribute("aria-labelledby");
    const labelId = dialog.getAttribute("aria-labelledby");
    expect(document.getElementById(labelId!)).toHaveTextContent("Test Modal Title");
  });

  it("locks background scroll when open", () => {
    const { unmount } = render(<ModalHarness initialOpen={true} />);
    expect(document.body.style.overflow).toBe("hidden");
    unmount();
    expect(document.body.style.overflow).not.toBe("hidden");
  });

  it("focuses inside the dialog on open", async () => {
    render(<ModalHarness initialOpen={true} />);
    const dialog = screen.getByRole("dialog");
    expect(dialog.contains(document.activeElement)).toBe(true);
  });

  it("closes when Escape key is pressed", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<ModalHarness initialOpen={true} onClose={onClose} />);
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalled();
  });

  it("closes on backdrop click", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<ModalHarness initialOpen={true} onClose={onClose} />);
    const backdrop = screen.getByTestId("modal-backdrop");
    await user.click(backdrop);
    expect(onClose).toHaveBeenCalled();
  });

  it("traps focus with Tab and Shift+Tab", async () => {
    const user = userEvent.setup();
    render(<ModalHarness initialOpen={true} />);
    const closeBtn = screen.getByLabelText(/close/i);
    const input1 = screen.getByTestId("input-1");
    const input2 = screen.getByTestId("input-2");
    const submitBtn = screen.getByTestId("submit-btn");

    expect(document.activeElement).toBe(closeBtn);

    await user.tab();
    expect(document.activeElement).toBe(input1);

    await user.tab();
    expect(document.activeElement).toBe(input2);

    await user.tab();
    expect(document.activeElement).toBe(submitBtn);

    // Tab wraps back to first element (closeBtn)
    await user.tab();
    expect(document.activeElement).toBe(closeBtn);

    // Shift+Tab wraps back to last element (submitBtn)
    await user.tab({ shift: true });
    expect(document.activeElement).toBe(submitBtn);
  });
});
