import { render, screen } from "@testing-library/react";
import { FolderOpen } from "lucide-react";
import { describe, expect, it } from "vitest";
import { DataTable, type Column } from "./DataTable";

interface TestRow {
  id: number;
  title: string;
  status: string;
}

describe("DataTable", () => {
  const columns: Column<TestRow>[] = [
    { key: "id", header: "ID", render: (r) => `#${r.id}` },
    { key: "title", header: "Title", render: (r) => r.title },
    { key: "status", header: "Status", render: (r) => r.status },
  ];

  const rows: TestRow[] = [
    { id: 1, title: "First Ticket", status: "open" },
    { id: 2, title: "Second Ticket", status: "done" },
  ];

  it("renders sticky thead with header columns", () => {
    const { container } = render(<DataTable columns={columns} rows={rows} />);
    const thead = container.querySelector("thead");
    expect(thead).toBeInTheDocument();
    expect(thead?.className).toContain("sticky");
    expect(thead?.className).toContain("top-0");
    expect(thead?.textContent).toContain("ID");
    expect(thead?.textContent).toContain("Title");
    expect(thead?.textContent).toContain("Status");
  });

  it("renders rows on desktop and stacked card-rows below md breakpoint", () => {
    const { container } = render(<DataTable columns={columns} rows={rows} />);
    // Desktop table rows
    expect(container.querySelectorAll("tbody tr")).toHaveLength(2);

    // Responsive card container for mobile
    const mobileCards = container.querySelectorAll("[data-testid='datatable-mobile-card']");
    expect(mobileCards).toHaveLength(2);
    expect(mobileCards[0].textContent).toContain("First Ticket");
    expect(mobileCards[0].textContent).toContain("Title");
  });

  it("renders emptyState slot when rows is empty", () => {
    render(
      <DataTable
        columns={columns}
        rows={[]}
        emptyState={{
          icon: FolderOpen,
          title: "No tickets found",
          message: "Try adjusting filters",
        }}
      />
    );
    expect(screen.getByText("No tickets found")).toBeInTheDocument();
    expect(screen.getByText("Try adjusting filters")).toBeInTheDocument();
  });

  it("renders rowAction slot per row", () => {
    const { container } = render(
      <DataTable
        columns={columns}
        rows={rows}
        rowAction={(r) => <a href={`/tickets/${r.id}`}>View</a>}
      />
    );
    // Desktop row actions
    const tableLinks = container.querySelectorAll("tbody a");
    expect(tableLinks).toHaveLength(2);
    expect(tableLinks[0]).toHaveAttribute("href", "/tickets/1");
  });
});
