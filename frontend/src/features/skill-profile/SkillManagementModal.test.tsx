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

import { SkillManagementModal } from "./SkillManagementModal";
import { renderWithQuery } from "../../test-utils";

const USER_PROFILE = {
  skills: [
    { name: "Kubernetes", proficiency: "Expert" },
  ],
  years_experience: 6,
  bio: "Cloud infrastructure engineer.",
};

beforeEach(() => {
  vi.resetAllMocks();
});

describe("SkillManagementModal", () => {
  it("loads target user profile and submits updates", async () => {
    api.GET.mockResolvedValue({ data: USER_PROFILE });
    api.PUT.mockResolvedValue({ data: USER_PROFILE });
    const onClose = vi.fn();

    renderWithQuery(
      <SkillManagementModal
        open={true}
        onClose={onClose}
        userId={42}
        userName="Bob Builder"
      />
    );

    expect(await screen.findByText("Manage Skills: Bob Builder")).toBeInTheDocument();
    expect(await screen.findByText("Kubernetes")).toBeInTheDocument();

    const input = screen.getByPlaceholderText("e.g., Database");
    await userEvent.type(input, "Terraform{enter}");
    expect(screen.getByText("Terraform")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    await waitFor(() => {
      expect(api.PUT).toHaveBeenCalledWith("/api/users/{user_id}/skill-profile", {
        params: { path: { user_id: 42 } },
        body: {
          skills: [
            { name: "Kubernetes", proficiency: "Expert" },
            { name: "Terraform", proficiency: null },
          ],
          years_experience: 6,
          bio: "Cloud infrastructure engineer.",
        },
      });
      expect(onClose).toHaveBeenCalled();
    });
  });

  it("rejects duplicate skill tags inside the modal", async () => {
    api.GET.mockResolvedValue({ data: USER_PROFILE });

    renderWithQuery(
      <SkillManagementModal
        open={true}
        onClose={vi.fn()}
        userId={42}
        userName="Bob Builder"
      />
    );

    expect(await screen.findByText("Kubernetes")).toBeInTheDocument();
    const input = screen.getByPlaceholderText("e.g., Database");
    await userEvent.type(input, "kubernetes{enter}");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Duplicate skill tag: 'kubernetes' is already added"
    );
  });
});
