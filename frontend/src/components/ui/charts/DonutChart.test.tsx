import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DonutChart } from "./DonutChart";

describe("DonutChart", () => {
  const sampleData = [
    { label: "Open", value: 10, color: "#2563eb" },
    { label: "In Progress", value: 5, color: "#4f46e5" },
    { label: "Done", value: 15, color: "#16a34a" },
  ];

  it("renders with role='img' and an aria-label summarizing the values", () => {
    render(<DonutChart data={sampleData} title="Ticket Statuses" />);
    const chart = screen.getByRole("img", { name: /ticket statuses/i });
    expect(chart).toBeInTheDocument();
    const ariaLabel = chart.getAttribute("aria-label") ?? "";
    expect(ariaLabel).toContain("Open: 10");
    expect(ariaLabel).toContain("In Progress: 5");
    expect(ariaLabel).toContain("Done: 15");
  });

  it("renders the correct number of segments", () => {
    const { container } = render(<DonutChart data={sampleData} title="Status" />);
    const segments = container.querySelectorAll("circle[data-segment]");
    expect(segments.length).toBe(sampleData.length);
  });

  it("renders an empty-state message when data is empty or all zeros", () => {
    const { rerender } = render(<DonutChart data={[]} title="Empty Chart" />);
    expect(screen.getByText(/no data to display/i)).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();

    rerender(
      <DonutChart
        data={[
          { label: "Open", value: 0 },
          { label: "Done", value: 0 },
        ]}
        title="Zero Values"
      />
    );
    expect(screen.getByText(/no data to display/i)).toBeInTheDocument();
  });
});
