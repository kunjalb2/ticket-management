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

import RosterPage from "./TeamRosterPage";
import { renderWithRouter } from "../../test-utils";
import type { UserPublic } from "../../api/client";

const LEADER_USER: UserPublic = {
  id: 10,
  full_name: "Leader User",
  email: "leader@example.com",
  role: "team_leader",
  team: { id: 1, name: "PHP" },
  is_active: true,
};

const MEMBERS = [
  { id: 2, full_name: "Alice", email: "a@example.com", role: "team_member" },
  { id: 3, full_name: "Raj", email: "r@example.com", role: "team_member" },
];

beforeEach(() => {
  vi.resetAllMocks();
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/teams/led")
      return { data: [{ id: 1, name: "PHP" }, { id: 2, name: "Java" }] };
    if (path === "/api/teams") return { data: [] };
    if (path === "/api/teams/{team_id}/members")
      return { data: MEMBERS };
    return { data: [] };
  });
});

describe("RosterPage", () => {
  it("lists the teams a leader leads and shows members of the first", async () => {
    renderWithRouter(<RosterPage />, { user: LEADER_USER });
    const picker = await screen.findByLabelText("Choose team");
    expect(picker).toHaveValue("1");
    expect(await screen.findByText("a@example.com")).toBeInTheDocument();
    expect(screen.getByText("r@example.com")).toBeInTheDocument();
  });

  it("switches teams via the picker and refetches", async () => {
    renderWithRouter(<RosterPage />, { user: LEADER_USER });
    await screen.findByText("a@example.com");

    api.GET.mockImplementation(async (p: string) => {
      if (p === "/api/teams/led")
        return { data: [{ id: 1, name: "PHP" }, { id: 2, name: "Java" }] };
      if (p === "/api/teams/{team_id}/members")
        return { data: [{ id: 9, full_name: "J", email: "j@example.com", role: "team_member" }] };
      return { data: [] };
    });

    await userEvent.selectOptions(screen.getByLabelText("Choose team"), "2");

    await waitFor(() =>
      expect(api.GET).toHaveBeenCalledWith("/api/teams/{team_id}/members", {
        params: { path: { team_id: 2 } },
      }),
    );
    expect(await screen.findByText("j@example.com")).toBeInTheDocument();
  });

  it("shows the API error when the server refuses the roster (403)", async () => {
    api.GET.mockImplementation(async (p: string) => {
      if (p === "/api/teams/led") return { data: [{ id: 1, name: "PHP" }] };
      if (p === "/api/teams/{team_id}/members")
        return {
          data: null,
          error: { detail: "You can only view rosters of teams you lead" },
          response: { status: 403 },
        };
      return { data: [] };
    });

    renderWithRouter(<RosterPage />, { user: LEADER_USER });
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "You can only view rosters of teams you lead",
    );
  });
});
