import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
  PATCH: vi.fn(),
  PUT: vi.fn(),
  DELETE: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import TeamsPage from "./TeamsPage";
import { renderWithRouter } from "../../test-utils";

const TEAM = {
  id: 1,
  name: "PHP",
  description: "PHP Team Description",
  is_active: true,
  leaders: [],
  member_count: 3,
};

beforeEach(() => {
  vi.resetAllMocks();
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/teams") return { data: [TEAM] };
    if (path === "/api/users")
      return { data: [{ id: 5, full_name: "New Lead" }] };
    return { data: [] };
  });
});

describe("TeamsPage", () => {
  it("renders the team list without an inline form on load", async () => {
    renderWithRouter(<TeamsPage />);
    expect(await screen.findByText("PHP")).toBeInTheDocument();
    expect(screen.getByText(/3 members/)).toBeInTheDocument();
    expect(screen.getByText(/Leaders:/)).toHaveTextContent("Leaders: none");
    expect(screen.queryByPlaceholderText("Team name (e.g., PHP)")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /new team/i })).toBeInTheDocument();
  });

  it("opens modal on New Team click and submits creation", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...TEAM, id: 2, name: "Java" } });
    renderWithRouter(<TeamsPage />);

    const newBtn = await screen.findByRole("button", { name: /new team/i });
    await user.click(newBtn);

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    await user.type(screen.getByPlaceholderText("Team name (e.g., PHP)"), "Java");
    await user.click(screen.getByRole("button", { name: "Create" }));

    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/teams", {
        body: { name: "Java", description: null },
      }),
    );
  });

  it("opens modal pre-filled on Edit and updates list on save", async () => {
    const user = userEvent.setup();
    api.PATCH.mockResolvedValue({ data: { ...TEAM, name: "PHP Core" } });
    renderWithRouter(<TeamsPage />);

    const editBtn = await screen.findByRole("button", { name: /edit/i });
    await user.click(editBtn);

    expect(screen.getByRole("dialog")).toBeInTheDocument();
    const nameInput = screen.getByPlaceholderText("Team name (e.g., PHP)");
    expect(nameInput).toHaveValue("PHP");

    await user.clear(nameInput);
    await user.type(nameInput, "PHP Core");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/teams/{team_id}", {
        params: { path: { team_id: 1 } },
        body: { name: "PHP Core", description: "PHP Team Description" },
      }),
    );
  });

  it("surfaces duplicate-name errors inside the modal", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      data: null,
      error: { detail: "A team with this name already exists" },
    });
    renderWithRouter(<TeamsPage />);

    await user.click(await screen.findByRole("button", { name: /new team/i }));
    await user.type(screen.getByPlaceholderText("Team name (e.g., PHP)"), "PHP");
    await user.click(screen.getByRole("button", { name: "Create" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "A team with this name already exists",
    );
  });

  it("sends deactivate for an active team", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: { ...TEAM, is_active: false } });
    renderWithRouter(<TeamsPage />);

    await user.click(await screen.findByRole("button", { name: /deactivate/i }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/teams/{team_id}/deactivate", {
        params: { path: { team_id: 1 } },
      }),
    );
  });

  it("assigns a chosen leader to the team", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: TEAM });
    renderWithRouter(<TeamsPage />);

    expect(await screen.findByText("New Lead")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Choose leader to add"), "5");
    await user.click(screen.getByRole("button", { name: "Assign" }));

    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/teams/{team_id}/leaders", {
        params: { path: { team_id: 1 } },
        body: { user_id: 5 },
      }),
    );
  });

  it("row actions have accessible names disambiguating the target team (US8)", async () => {
    renderWithRouter(<TeamsPage />);
    await screen.findByText("PHP");
    expect(screen.getByRole("button", { name: "Edit team PHP" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Deactivate team PHP" })).toBeInTheDocument();
  });
});
