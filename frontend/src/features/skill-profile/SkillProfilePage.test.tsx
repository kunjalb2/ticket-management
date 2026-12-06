import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  PUT: vi.fn(),
  POST: vi.fn(),
  PATCH: vi.fn(),
  DELETE: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import SkillProfilePage from "./SkillProfilePage";
import { renderWithQuery } from "../../test-utils";

const PROFILE = {
  skills: [
    { name: "Database", proficiency: "Expert" },
    { name: "QA", proficiency: "Intermediate" },
  ],
  years_experience: 5,
  bio: "Test automation.",
  updated_at: "2026-10-30T00:00:00",
};

beforeEach(() => {
  vi.resetAllMocks();
});

describe("SkillProfilePage", () => {
  it("loads the existing profile into the form", async () => {
    api.GET.mockResolvedValue({ data: PROFILE });
    renderWithQuery(<SkillProfilePage />);

    expect(await screen.findByText("Database")).toBeInTheDocument();
    expect(screen.getByText("QA")).toBeInTheDocument();
    expect(
      screen.getByDisplayValue("Test automation."),
    ).toBeInTheDocument();
  });

  it("adds, changes proficiency, and removes skill tags", async () => {
    api.GET.mockResolvedValue({ data: PROFILE });
    renderWithQuery(<SkillProfilePage />);

    const input = await screen.findByPlaceholderText("e.g., Database");
    await userEvent.type(input, "PHP{enter}");
    expect(screen.getByText("PHP")).toBeInTheDocument();

    const profSelect = screen.getByLabelText("Proficiency for PHP");
    await userEvent.selectOptions(profSelect, "Beginner");
    expect(profSelect).toHaveValue("Beginner");

    await userEvent.click(screen.getByRole("button", { name: "Remove skill QA" }));
    expect(screen.queryByText("QA")).not.toBeInTheDocument();
  });

  it("prevents duplicate skill tags case-insensitively", async () => {
    api.GET.mockResolvedValue({ data: PROFILE });
    renderWithQuery(<SkillProfilePage />);

    const input = await screen.findByPlaceholderText("e.g., Database");
    await userEvent.type(input, "database{enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Duplicate skill tag: 'database' is already added"
    );
  });

  it("saves the profile with current values", async () => {
    api.GET.mockResolvedValue({ data: PROFILE });
    api.PUT.mockResolvedValue({ data: PROFILE });
    renderWithQuery(<SkillProfilePage />);

    await userEvent.click(await screen.findByRole("button", { name: "Save profile" }));
    await waitFor(() =>
      expect(api.PUT).toHaveBeenCalledWith("/api/me/skill-profile", {
        body: {
          skills: [
            { name: "Database", proficiency: "Expert" },
            { name: "QA", proficiency: "Intermediate" },
          ],
          years_experience: 5,
          bio: "Test automation.",
        },
      }),
    );
    expect(await screen.findByRole("status")).toHaveTextContent("Profile saved.");
  });

  it("allows saving with empty skill list (FR-004)", async () => {
    api.GET.mockResolvedValue({
      data: { ...PROFILE, skills: [] },
    });
    api.PUT.mockResolvedValue({
      data: { ...PROFILE, skills: [] },
    });
    renderWithQuery(<SkillProfilePage />);

    await userEvent.click(await screen.findByRole("button", { name: "Save profile" }));
    await waitFor(() =>
      expect(api.PUT).toHaveBeenCalledWith("/api/me/skill-profile", {
        body: {
          skills: [],
          years_experience: 5,
          bio: "Test automation.",
        },
      }),
    );
  });
});
