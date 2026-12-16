import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TriageSuggestionStrip } from "./TriageSuggestionStrip";
import type { TriageSuggestionResult } from "../../api/client";

const suggestion: TriageSuggestionResult = {
  status: "suggestion",
  category: { id: 3, name: "Network" },
  priority: "high",
  summary: "Intermittent VPN disconnects blocking internal tool access",
  rationale: "Work is fully blocked and started today, so high rather than critical.",
};

describe("TriageSuggestionStrip", () => {
  it("renders category, priority badge, summary and rationale", () => {
    render(
      <TriageSuggestionStrip
        result={suggestion}
        loading={false}
        onApply={vi.fn()}
        onDismiss={vi.fn()}
      />,
    );
    expect(screen.getByTestId("triage-category")).toHaveTextContent("Network");
    expect(screen.getByText("high")).toBeInTheDocument();
    expect(screen.getByTestId("triage-summary")).toHaveTextContent(
      "Intermittent VPN disconnects",
    );
    expect(screen.getByTestId("triage-rationale")).toHaveTextContent(
      "Work is fully blocked",
    );
  });

  it("Apply invokes onApply with the shown suggestion parts", () => {
    const onApply = vi.fn();
    render(
      <TriageSuggestionStrip
        result={suggestion}
        loading={false}
        onApply={onApply}
        onDismiss={vi.fn()}
      />,
    );
    fireEvent.click(screen.getByTestId("triage-apply"));
    expect(onApply).toHaveBeenCalledWith({
      category: { id: 3, name: "Network" },
      priority: "high",
      summary: "Intermittent VPN disconnects blocking internal tool access",
      rationale:
        "Work is fully blocked and started today, so high rather than critical.",
    });
  });

  it("Dismiss invokes onDismiss and renders nothing after", () => {
    const onDismiss = vi.fn();
    const { unmount } = render(
      <TriageSuggestionStrip
        result={suggestion}
        loading={false}
        onApply={vi.fn()}
        onDismiss={onDismiss}
      />,
    );
    fireEvent.click(screen.getByTestId("triage-dismiss"));
    expect(onDismiss).toHaveBeenCalledTimes(1);
    // The parent clears `result` on dismiss → the strip renders nothing.
    unmount();
    const { container } = render(
      <TriageSuggestionStrip
        result={null}
        loading={false}
        onApply={vi.fn()}
        onDismiss={vi.fn()}
      />,
    );
    expect(container).toBeEmptyDOMElement();
  });

  it("no-suggestion state is calm — no error styling, no Apply/Dismiss", () => {
    render(
      <TriageSuggestionStrip
        result={{ status: "no_suggestion", reason: "misconfigured" }}
        loading={false}
        onApply={vi.fn()}
        onDismiss={vi.fn()}
      />,
    );
    const strip = screen.getByTestId("triage-strip");
    expect(strip).not.toHaveClass("border-red");
    expect(strip.className).not.toMatch(/red/);
    expect(screen.queryByTestId("triage-apply")).not.toBeInTheDocument();
    expect(screen.queryByTestId("triage-dismiss")).not.toBeInTheDocument();
    expect(screen.getByText(/no suggestion available/i)).toBeInTheDocument();
  });

  it("loading state shows an indicator and renders no buttons", () => {
    render(
      <TriageSuggestionStrip
        result={null}
        loading={true}
        onApply={vi.fn()}
        onDismiss={vi.fn()}
      />,
    );
    expect(screen.getByText(/getting a suggestion/i)).toBeInTheDocument();
    expect(screen.queryByTestId("triage-apply")).not.toBeInTheDocument();
  });
});
