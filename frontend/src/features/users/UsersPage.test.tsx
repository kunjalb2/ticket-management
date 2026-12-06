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

import UsersPage from "./UsersPage";
import { renderWithRouter } from "../../test-utils";

const USER = {
  id: 2,
  full_name: "Bob",
  email: "bob@example.com",
  role: "team_member" as const,
  team: { id: 1, name: "PHP" },
  is_active: true,
};

beforeEach(() => {
  vi.resetAllMocks();
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/users") return { data: [USER] };
    if (path === "/api/teams")
      return { data: [{ id: 1, name: "PHP", is_active: true }] };
    return { data: [] };
  });
});

describe("UsersPage", () => {
  it("renders the user list without inline form on load", async () => {
    renderWithRouter(<UsersPage />);
    expect(await screen.findByText("bob@example.com")).toBeInTheDocument();
    expect(screen.queryByPlaceholderText("Full name")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /new user/i })).toBeInTheDocument();
  });

  it("opens modal on New User and creates a member with role and team", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: USER });
    renderWithRouter(<UsersPage />);

    await user.click(await screen.findByRole("button", { name: /new user/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("Full name"), "Alice");
    await user.type(screen.getByPlaceholderText("Email"), "alice@example.com");
    await user.type(
      screen.getByPlaceholderText("Password (min 10 chars)"),
      "long-enough-pass",
    );
    await user.selectOptions(screen.getByLabelText("Role"), "team_member");
    await user.selectOptions(screen.getByLabelText("Team"), "1");
    await user.click(screen.getByRole("button", { name: "Create" }));

    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/users", {
        body: {
          full_name: "Alice",
          email: "alice@example.com",
          password: "long-enough-pass",
          role: "team_member",
          team_id: 1,
        },
      }),
    );
  });

  it("opens modal on Edit and sends role change on save", async () => {
    const user = userEvent.setup();
    api.PATCH.mockResolvedValue({ data: USER });
    renderWithRouter(<UsersPage />);

    await user.click(await screen.findByRole("button", { name: /edit/i }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Role"), "team_leader");
    await user.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/users/{user_id}", {
        params: { path: { user_id: 2 } },
        body: {
          full_name: "Bob",
          email: "bob@example.com",
          role: "team_leader",
          team_id: 1,
        },
      }),
    );
  });

  it("surfaces duplicate-email errors inside the modal", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({
      data: null,
      error: { detail: "A user with this email already exists" },
    });
    renderWithRouter(<UsersPage />);

    await user.click(await screen.findByRole("button", { name: /new user/i }));
    await user.type(screen.getByPlaceholderText("Full name"), "X");
    await user.type(screen.getByPlaceholderText("Email"), "bob@example.com");
    await user.type(
      screen.getByPlaceholderText("Password (min 10 chars)"),
      "long-enough-pass",
    );
    await user.selectOptions(screen.getByLabelText("Team"), "1");
    await user.click(screen.getByRole("button", { name: "Create" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "A user with this email already exists",
    );
  });

  it("sends deactivation for an active user", async () => {
    const user = userEvent.setup();
    api.PATCH.mockResolvedValue({ data: USER });
    renderWithRouter(<UsersPage />);

    await user.click(await screen.findByRole("button", { name: /deactivate/i }));
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/users/{user_id}", {
        params: { path: { user_id: 2 } },
        body: { is_active: false },
      }),
    );
  });

  it("row actions have accessible names disambiguating the target user (US8)", async () => {
    renderWithRouter(<UsersPage />);
    await screen.findByText("Bob");
    expect(screen.getByRole("button", { name: "Manage skills for Bob" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Edit user Bob" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Deactivate user Bob" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reset password for Bob" })).toBeInTheDocument();
  });

  it("renders compact skill tags and opens Manage Skills modal on action click", async () => {
    const userWithSkills = {
      ...USER,
      skills: ["React", "TypeScript", "Tailwind", "Node"],
    };
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/users") return { data: [userWithSkills] };
      if (path === "/api/teams") return { data: [{ id: 1, name: "PHP", is_active: true }] };
      if (path === "/api/users/{user_id}/skill-profile") {
        return { data: { skills: [{ name: "React", proficiency: "Expert" }] } };
      }
      return { data: [] };
    });

    const user = userEvent.setup();
    renderWithRouter(<UsersPage />);

    expect(await screen.findByText("React")).toBeInTheDocument();
    expect(screen.getByText("TypeScript")).toBeInTheDocument();
    expect(screen.getByText("Tailwind")).toBeInTheDocument();
    expect(screen.getByText("+1")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Manage skills for Bob" }));
    expect(await screen.findByText("Manage Skills: Bob")).toBeInTheDocument();
  });
});
