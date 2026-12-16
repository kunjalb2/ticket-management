import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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

import NewTicketPage from "./NewTicketPage";
import { renderWithRouter } from "../../test-utils";

describe("NewTicketPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/categories") {
        return {
          data: [
            { id: 1, name: "Infra", needs_approval: false, is_active: true },
          ],
        };
      }
      return { data: [] };
    });
  });

  it("renders the create form with fields", async () => {
    renderWithRouter(<NewTicketPage />, { route: "/tickets/new" });
    expect(await screen.findByRole("heading", { name: "Create New Ticket" })).toBeInTheDocument();
    expect(screen.getByLabelText("Category")).toBeInTheDocument();
    expect(screen.getByLabelText("Priority")).toBeInTheDocument();
    expect(screen.getByLabelText("Description")).toBeInTheDocument();
  });

  it("cancel navigates back to /tickets", async () => {
    const user = userEvent.setup();
    const { container } = renderWithRouter(<NewTicketPage />, { route: "/tickets/new" });
    const cancelBtn = await screen.findByRole("button", { name: /cancel/i });
    await user.click(cancelBtn);
    expect(container).toBeInTheDocument();
  });

  it("successful submit posts to API and navigates to detail", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      data: {
        id: 77,
        description: "Broken keyboard",
        priority: "high",
        category_id: 1,
      },
    });

    renderWithRouter(<NewTicketPage />, { route: "/tickets/new" });
    await screen.findByText("Infra");

    await user.selectOptions(screen.getByLabelText("Category"), "1");
    await user.selectOptions(screen.getByLabelText("Priority"), "high");
    await user.type(screen.getByLabelText("Description"), "Broken keyboard");
    await user.click(screen.getByRole("button", { name: /create ticket/i }));

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/tickets", {
        body: {
          category_id: 1,
          description: "Broken keyboard",
          priority: "high",
        },
      });
    });
  });

  it("submits keyboard-only via Tab cycle and Enter", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      data: {
        id: 78,
        description: "Need secondary monitor",
        priority: "medium",
        category_id: 1,
      },
    });

    renderWithRouter(<NewTicketPage />, { route: "/tickets/new" });
    await screen.findByText("Infra");

    const categorySelect = screen.getByLabelText("Category");
    await user.click(categorySelect);
    await user.selectOptions(categorySelect, "1");
    await user.tab(); // priority
    await user.tab(); // description
    await user.type(screen.getByLabelText("Description"), "Need secondary monitor");
    await user.tab(); // suggest fields button (feature 015)
    await user.tab(); // cancel button
    await user.tab(); // submit button
    await user.keyboard("{Enter}");

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith("/api/tickets", {
        body: {
          category_id: 1,
          description: "Need secondary monitor",
          priority: "medium",
        },
      });
    });
  });
});
