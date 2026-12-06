import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { BarChart } from "./BarChart";

describe("BarChart", () => {
  const sampleData = [
    { label: "Frontend", value: 12 },
    { label: "Backend", value: 8 },
    { label: "Design", value: 4 },
  ];

  it("renders with role='img' and an aria-label summarizing the values", () => {
    render(<BarChart data={sampleData} title="Team Distribution" />);
    const chart = screen.getByRole("img", { name: /team distribution/i });
    expect(chart).toBeInTheDocument();
    const ariaLabel = chart.getAttribute("aria-label") ?? "";
    expect(ariaLabel).toContain("Frontend: 12");
    expect(ariaLabel).toContain("Backend: 8");
    expect(ariaLabel).toContain("Design: 4");
  });

  it("renders the correct number of bars", () => {
    const { container } = render(<BarChart data={sampleData} title="Distribution" />);
    const bars = container.querySelectorAll("rect[data-bar]");
    expect(bars.length).toBe(sampleData.length);
  });

  it("renders an empty-state message when data is empty or all zeros", () => {
    const { rerender } = render(<BarChart data={[]} title="Empty Bar Chart" />);
    expect(screen.getByText(/no data to display/i)).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();

    rerender(
      <BarChart
        data={[
          { label: "Frontend", value: 0 },
          { label: "Backend", value: 0 },
        ]}
        title="Zero Bar Chart"
      />
    );
    expect(screen.getByText(/no data to display/i)).toBeInTheDocument();
  });
});
