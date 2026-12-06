import { render, screen, act, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { ToastProvider, useToast } from "./Toast";

function TestConsumer() {
  const { show } = useToast();

  return (
    <div>
      <button
        onClick={() => show({ kind: "success", message: "Item saved successfully" })}
      >
        Trigger Success
      </button>
      <button
        onClick={() => show({ kind: "error", message: "Failed to save item" })}
      >
        Trigger Error
      </button>
    </div>
  );
}

describe("Toast Component and Hook", () => {
  it("throws an error when useToast is used outside of ToastProvider", () => {
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});

    expect(() => render(<TestConsumer />)).toThrow(
      "useToast must be used within a ToastProvider"
    );

    consoleError.mockRestore();
  });

  it("renders a success toast with role=status and aria-live=polite", () => {
    render(
      <ToastProvider>
        <TestConsumer />
      </ToastProvider>
    );

    const triggerBtn = screen.getByRole("button", { name: "Trigger Success" });
    fireEvent.click(triggerBtn);

    const toast = screen.getByRole("status");
    expect(toast).toBeInTheDocument();
    expect(toast).toHaveTextContent("Item saved successfully");
    expect(toast).toHaveAttribute("aria-live", "polite");
  });

  it("renders an error toast with role=alert", () => {
    render(
      <ToastProvider>
        <TestConsumer />
      </ToastProvider>
    );

    const triggerBtn = screen.getByRole("button", { name: "Trigger Error" });
    fireEvent.click(triggerBtn);

    const alert = screen.getByRole("alert");
    expect(alert).toBeInTheDocument();
    expect(alert).toHaveTextContent("Failed to save item");
  });

  it("auto-dismisses the toast after 5 seconds", () => {
    vi.useFakeTimers();
    try {
      render(
        <ToastProvider>
          <TestConsumer />
        </ToastProvider>
      );

      const triggerBtn = screen.getByRole("button", { name: "Trigger Success" });
      fireEvent.click(triggerBtn);

      expect(screen.getByText("Item saved successfully")).toBeInTheDocument();

      act(() => {
        vi.advanceTimersByTime(4900);
      });
      expect(screen.getByText("Item saved successfully")).toBeInTheDocument();

      act(() => {
        vi.advanceTimersByTime(200);
      });
      expect(screen.queryByText("Item saved successfully")).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it("stacks multiple toasts simultaneously", () => {
    render(
      <ToastProvider>
        <TestConsumer />
      </ToastProvider>
    );

    const successBtn = screen.getByRole("button", { name: "Trigger Success" });
    const errorBtn = screen.getByRole("button", { name: "Trigger Error" });

    fireEvent.click(successBtn);
    fireEvent.click(errorBtn);

    expect(screen.getByText("Item saved successfully")).toBeInTheDocument();
    expect(screen.getByText("Failed to save item")).toBeInTheDocument();
  });

  it("has a non-blocking container with pointer-events-none and toast item pointer-events-auto", () => {
    render(
      <ToastProvider>
        <TestConsumer />
      </ToastProvider>
    );

    const successBtn = screen.getByRole("button", { name: "Trigger Success" });
    fireEvent.click(successBtn);

    const toast = screen.getByRole("status");
    expect(toast.closest("[data-testid='toast-viewport']")).toHaveClass(
      "pointer-events-none"
    );
    expect(toast).toHaveClass("pointer-events-auto");
  });

  it("allows dismissing manually via close button", () => {
    render(
      <ToastProvider>
        <TestConsumer />
      </ToastProvider>
    );

    const successBtn = screen.getByRole("button", { name: "Trigger Success" });
    fireEvent.click(successBtn);

    const dismissBtn = screen.getByRole("button", { name: /dismiss|close/i });
    fireEvent.click(dismissBtn);

    expect(screen.queryByText("Item saved successfully")).not.toBeInTheDocument();
  });
});
