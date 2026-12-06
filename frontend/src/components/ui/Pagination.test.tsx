import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Pagination } from "./Pagination";

describe("Pagination", () => {
  it("renders range display and triggers page changes on prev/next clicks", async () => {
    const handlePageChange = vi.fn();
    render(
      <Pagination
        page={2}
        pageSize={20}
        total={45}
        onPageChange={handlePageChange}
      />
    );

    // Range display: e.g. "21–40 of 45" or "21-40 of 45"
    expect(screen.getByText(/21[–-]40 of 45/)).toBeInTheDocument();

    const prevBtn = screen.getByRole("button", { name: /previous/i });
    const nextBtn = screen.getByRole("button", { name: /next/i });

    expect(prevBtn).not.toBeDisabled();
    expect(nextBtn).not.toBeDisabled();

    await userEvent.click(prevBtn);
    expect(handlePageChange).toHaveBeenCalledWith(1);

    await userEvent.click(nextBtn);
    expect(handlePageChange).toHaveBeenCalledWith(3);
  });

  it("hides itself when total <= pageSize", () => {
    const { container } = render(
      <Pagination
        page={1}
        pageSize={20}
        total={15}
        onPageChange={() => {}}
      />
    );
    expect(container.firstChild).toBeNull();
  });

  it("disables prev on first page and disables next on last page", () => {
    const { rerender } = render(
      <Pagination
        page={1}
        pageSize={20}
        total={45}
        onPageChange={() => {}}
      />
    );
    expect(screen.getByRole("button", { name: /previous/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /next/i })).not.toBeDisabled();

    rerender(
      <Pagination
        page={3}
        pageSize={20}
        total={45}
        onPageChange={() => {}}
      />
    );
    expect(screen.getByRole("button", { name: /previous/i })).not.toBeDisabled();
    expect(screen.getByRole("button", { name: /next/i })).toBeDisabled();
  });

  it("clamps out-of-range page to last valid page", () => {
    const handlePageChange = vi.fn();
    render(
      <Pagination
        page={5}
        pageSize={20}
        total={45}
        onPageChange={handlePageChange}
      />
    );
    // 45 items with pageSize 20 has max page 3
    expect(handlePageChange).toHaveBeenCalledWith(3);
  });
});
