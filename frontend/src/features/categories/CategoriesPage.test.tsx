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

import CategoriesPage from "./CategoriesPage";
import { renderWithRouter } from "../../test-utils";

const CATEGORY = {
  id: 1,
  name: "Bug",
  description: "Defects",
  needs_approval: true,
  is_active: true,
};

beforeEach(() => {
  vi.resetAllMocks();
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/categories") return { data: [CATEGORY] };
    return { data: [] };
  });
});

describe("CategoriesPage", () => {
  it("renders the category list without an inline form on load", async () => {
    renderWithRouter(<CategoriesPage isAdmin />);
    expect(await screen.findByText("Bug")).toBeInTheDocument();
    expect(screen.getByText("needs approval")).toBeInTheDocument();
    expect(screen.getByText("Defects")).toBeInTheDocument();
    expect(screen.queryByPlaceholderText("Category name (e.g., Bug)")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /new category/i })).toBeInTheDocument();
  });

  it("opens modal on New Category and submits creation with needs-approval flag", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...CATEGORY, id: 2, name: "Feature Request" } });
    renderWithRouter(<CategoriesPage isAdmin />);

    await user.click(await screen.findByRole("button", { name: /new category/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("Category name (e.g., Bug)"), "Feature Request");
    await user.type(screen.getByPlaceholderText("Description (optional)"), "New functionality");
    await user.click(screen.getByLabelText("Needs approval"));
    await user.click(screen.getByRole("button", { name: "Create" }));

    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/categories", {
        body: { name: "Feature Request", description: "New functionality", needs_approval: true },
      }),
    );
  });

  it("opens modal on Edit and saves an edit including a flag change", async () => {
    const user = userEvent.setup();
    api.PATCH.mockResolvedValue({ data: { ...CATEGORY, needs_approval: false } });
    renderWithRouter(<CategoriesPage isAdmin />);

    await user.click(await screen.findByRole("button", { name: /edit/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    const checkbox = screen.getByLabelText("Needs approval");
    await user.click(checkbox); // true -> false
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/categories/{category_id}", {
        params: { path: { category_id: 1 } },
        body: { name: "Bug", description: "Defects", needs_approval: false },
      }),
    );
  });

  it("surfaces duplicate-name errors inside the modal", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      data: null,
      error: { detail: "A category with this name already exists" },
    });
    renderWithRouter(<CategoriesPage isAdmin />);

    await user.click(await screen.findByRole("button", { name: /new category/i }));
    await user.type(screen.getByPlaceholderText("Category name (e.g., Bug)"), "Bug");
    await user.click(screen.getByRole("button", { name: "Create" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "A category with this name already exists",
    );
  });
});

describe("CategoriesPage — staff read-only view (US2)", () => {
  it("hides all mutation controls for non-admin roles", async () => {
    renderWithRouter(<CategoriesPage isAdmin={false} />);
    expect(await screen.findByText("Bug")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /new category/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /edit/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /deactivate/i })).not.toBeInTheDocument();
  });

  it("still lists active categories read-only for staff", async () => {
    renderWithRouter(<CategoriesPage isAdmin={false} />);
    expect(await screen.findByText("needs approval")).toBeInTheDocument();
  });
});

describe("CategoriesPage — deactivate/reactivate + inactive toggle (US3)", () => {
  const INACTIVE = { ...CATEGORY, id: 2, name: "Legacy", is_active: false };

  beforeEach(() => {
    api.GET.mockImplementation(async (path: string, init?: { params?: { query?: { include_inactive?: boolean } } }) => {
      if (path !== "/api/categories") return { data: [] };
      return init?.params?.query?.include_inactive
        ? { data: [CATEGORY, INACTIVE] }
        : { data: [CATEGORY] };
    });
  });

  it("sends deactivate for an active category", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...CATEGORY, is_active: false } });
    renderWithRouter(<CategoriesPage isAdmin />);

    await user.click(await screen.findByRole("button", { name: /deactivate/i }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/categories/{category_id}/deactivate", {
        params: { path: { category_id: 1 } },
      }),
    );
  });

  it("reactivates an inactive category from the include-inactive listing", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...INACTIVE, is_active: true } });
    renderWithRouter(<CategoriesPage isAdmin />);

    await user.click(await screen.findByLabelText("Show inactive"));
    expect(await screen.findByText("Legacy")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /reactivate/i }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/categories/{category_id}/reactivate", {
        params: { path: { category_id: 2 } },
      }),
    );
  });

  it("hides the inactive toggle for non-admin roles", async () => {
    renderWithRouter(<CategoriesPage isAdmin={false} />);
    await screen.findByText("Bug");
    expect(screen.queryByLabelText("Show inactive")).not.toBeInTheDocument();
  });

  it("row actions have accessible names disambiguating the target category (US8)", async () => {
    renderWithRouter(<CategoriesPage />);
    await screen.findByText("Bug");
    expect(screen.getByRole("button", { name: "Edit category Bug" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Deactivate category Bug" })).toBeInTheDocument();
  });
});
