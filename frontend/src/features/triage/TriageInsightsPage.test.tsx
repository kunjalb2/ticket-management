import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createMemoryRouter, RouterProvider } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

const api = vi.hoisted(() => ({
  GET: vi.fn(),
  POST: vi.fn(),
}));

vi.mock("../../api/client", () => ({
  api,
  errorDetail: async (_r: Response, body: unknown) =>
    (body as { detail?: string })?.detail ?? "Request failed",
}));

import TriageInsightsPage from "./TriageInsightsPage";
import { routes } from "../../routes";

const INSIGHTS = {
  total: 4,
  applied: 1,
  overridden: 2,
  unused: 1,
  category_overrides: [
    {
      from_category_id: 7,
      from_category_name: "Hardware",
      to_category_id: 3,
      to_category_name: "Network",
      count: 2,
    },
  ],
};

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  const router = createMemoryRouter(
    [
      {
        path: "/triage-insights",
        element: (
          <QueryClientProvider client={queryClient}>
            <TriageInsightsPage />
          </QueryClientProvider>
        ),
      },
    ],
    { initialEntries: ["/triage-insights"] },
  );
  return render(<RouterProvider router={router} />);
}

describe("TriageInsightsPage", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets/triage-insights") {
        return { data: INSIGHTS };
      }
      return { data: [] };
    });
  });

  it("renders the routed view identity at /triage-insights", async () => {
    renderPage();
    expect(
      await screen.findByRole("heading", { name: "Triage Insights" }),
    ).toBeInTheDocument();
  });

  it("shows the applied/overridden/unused count tiles", async () => {
    renderPage();
    expect(await screen.findByTestId("triage-tile-applied")).toHaveTextContent(
      "1",
    );
    expect(screen.getByTestId("triage-tile-overridden")).toHaveTextContent(
      "2",
    );
    expect(screen.getByTestId("triage-tile-unused")).toHaveTextContent("1");
    expect(screen.getByTestId("triage-tile-total-recorded")).toHaveTextContent(
      "4",
    );
  });

  it("lists the most-frequent category override pairs", async () => {
    renderPage();
    expect(await screen.findByText("Hardware")).toBeInTheDocument();
    expect(screen.getAllByText("Network").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Times overridden").length).toBeGreaterThan(0);
  });

  it("route is registered behind the leader/admin role guard", () => {
    // Principle VIII/FR-010: the view exists at its own URL and is gated to
    // team_leader/super_admin — members get 403 server-side.
    const shell = routes.find((r) => r.path === "/");
    const route = shell?.children?.find((r) => r.path === "triage-insights");
    expect(route).toBeDefined();
    const guard = (route as { element: { props: { roles?: string[] } } })
      .element.props.roles;
    expect(guard).toEqual(["team_leader", "super_admin"]);
  });

  it("renders a calm empty state when no overrides exist", async () => {
    api.GET.mockImplementation(async (path: string) => {
      if (path === "/api/tickets/triage-insights") {
        return {
          data: { total: 0, applied: 0, overridden: 0, unused: 0, category_overrides: [] },
        };
      }
      return { data: [] };
    });
    renderPage();
    expect(await screen.findByText("No overrides yet")).toBeInTheDocument();
  });
});
