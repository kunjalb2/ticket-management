import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import { CommentThread } from "./CommentThread";
import { renderWithRouter } from "../../test-utils";

const AUTHOR = { id: 7, full_name: "Rahul Verma", role: "team_member" };

const COMMENT = {
  id: 41,
  body: "Could you share your OS and network type?",
  is_question: true,
  author: AUTHOR,
  created_at: "2026-11-07T10:15:00",
};

const PLAIN_COMMENT = {
  id: 42,
  body: "Windows 11, corporate Wi-Fi.",
  is_question: false,
  author: AUTHOR,
  created_at: "2026-11-07T10:20:00",
};

function mockGet(comments: unknown[] = []) {
  api.GET.mockImplementation(async (path: string) => {
    if (path === "/api/tickets/{ticket_id}/comments") {
      return { data: comments };
    }
    return { data: [] };
  });
}

describe("CommentThread", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    mockGet();
  });

  it("renders comments chronologically with author name, role, and question badge", async () => {
    mockGet([COMMENT, PLAIN_COMMENT]);
    renderWithRouter(<CommentThread ticketId={16} />);

    const attributions = await screen.findAllByText(/Rahul Verma \(Team Member\)/);
    expect(attributions).toHaveLength(2);
    expect(screen.getByText("Could you share your OS and network type?")).toBeInTheDocument();
    expect(screen.getByTestId("question-badge")).toBeInTheDocument();
    // Plain comment has no badge.
    expect(screen.getAllByTestId("comment-item")).toHaveLength(2);
  });

  it("shows skeleton loading state while fetching", async () => {
    api.GET.mockImplementation(
      () => new Promise(() => undefined), // never resolves
    );
    renderWithRouter(<CommentThread ticketId={16} />);
    expect(screen.getByTestId("comments-loading")).toBeInTheDocument();
  });

  it("posts a comment, shows success toast, and clears the textarea", async () => {
    const user = userEvent.setup();
    api.POST.mockResolvedValue({ data: COMMENT });

    renderWithRouter(<CommentThread ticketId={16} />);
    const textarea = await screen.findByLabelText("Comment text");
    await user.type(textarea, "Need more details");
    await user.click(screen.getByTestId("mark-question"));
    await user.click(screen.getByRole("button", { name: "Comment" }));

    await waitFor(() => {
      expect(api.POST).toHaveBeenCalledWith(
        "/api/tickets/{ticket_id}/comments",
        {
          params: { path: { ticket_id: 16 } },
          body: { body: "Need more details", is_question: true },
        },
      );
    });
    expect(await screen.findByText("Comment added")).toBeInTheDocument();
    expect(textarea).toHaveValue("");
  });

  it("preserves textarea content when posting fails and shows an error toast", async () => {
    const user = userEvent.setup();
    api.POST.mockRejectedValue(new Error("Request failed"));

    renderWithRouter(<CommentThread ticketId={16} />);
    const textarea = await screen.findByLabelText("Comment text");
    await user.type(textarea, "Important draft text");
    await user.click(screen.getByRole("button", { name: "Comment" }));

    await waitFor(() => {
      expect(screen.getByText("Request failed")).toBeInTheDocument();
    });
    // FR-028: entered text survives the failure.
    expect(textarea).toHaveValue("Important draft text");
  });

  it("shows the empty state when no comments exist", async () => {
    renderWithRouter(<CommentThread ticketId={16} />);
    expect(await screen.findByText("No comments yet")).toBeInTheDocument();
  });
});
