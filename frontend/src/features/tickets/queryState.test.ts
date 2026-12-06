import { describe, expect, it } from "vitest";
import { parseTicketQuery, serializeTicketQuery, type TicketListQuery } from "./queryState";

describe("queryState", () => {
  it("parses valid search params into TicketListQuery", () => {
    const params = new URLSearchParams({
      q: "database",
      status: "open",
      priority: "high",
      category: "3",
      assignee: "5",
      team: "2",
      from: "2026-10-01",
      to: "2026-10-31",
      sort: "priority",
      order: "asc",
      page: "2",
    });

    const parsed = parseTicketQuery(params);
    expect(parsed).toEqual({
      q: "database",
      status: "open",
      priority: "high",
      category: 3,
      assignee: 5,
      team: 2,
      from: "2026-10-01",
      to: "2026-10-31",
      sort: "priority",
      order: "asc",
      page: 2,
    });
  });

  it("falls back to defaults on empty or invalid params", () => {
    const params = new URLSearchParams({
      status: "invalid_status",
      priority: "super_urgent",
      category: "not-a-number",
      sort: "invalid_field",
      order: "sideways",
      page: "-5",
    });

    const parsed = parseTicketQuery(params);
    expect(parsed).toEqual({
      q: "",
      status: undefined,
      priority: undefined,
      category: undefined,
      assignee: undefined,
      team: undefined,
      from: "",
      to: "",
      sort: "created_at",
      order: "desc",
      page: 1,
    });
  });

  it("clamps page to >= 1", () => {
    const zero = parseTicketQuery(new URLSearchParams({ page: "0" }));
    expect(zero.page).toBe(1);

    const negative = parseTicketQuery(new URLSearchParams({ page: "-10" }));
    expect(negative.page).toBe(1);

    const nonNum = parseTicketQuery(new URLSearchParams({ page: "abc" }));
    expect(nonNum.page).toBe(1);
  });

  it("serializes TicketListQuery to URLSearchParams omitting defaults and empty values", () => {
    const query: TicketListQuery = {
      q: "printer",
      status: "pending_approval",
      priority: "critical",
      category: 2,
      assignee: undefined,
      team: undefined,
      from: "",
      to: "",
      sort: "created_at", // default -> omitted
      order: "desc",       // default -> omitted
      page: 1,             // default -> omitted
    };

    const params = serializeTicketQuery(query);
    expect(params.get("q")).toBe("printer");
    expect(params.get("status")).toBe("pending_approval");
    expect(params.get("priority")).toBe("critical");
    expect(params.get("category")).toBe("2");
    expect(params.has("assignee")).toBe(false);
    expect(params.has("team")).toBe(false);
    expect(params.has("from")).toBe(false);
    expect(params.has("to")).toBe(false);
    expect(params.has("sort")).toBe(false);
    expect(params.has("order")).toBe(false);
    expect(params.has("page")).toBe(false);
  });

  it("serializes non-default sort, order, and page into URLSearchParams", () => {
    const query: TicketListQuery = {
      q: "",
      status: undefined,
      priority: undefined,
      category: undefined,
      assignee: undefined,
      team: undefined,
      from: "",
      to: "",
      sort: "priority",
      order: "asc",
      page: 3,
    };

    const params = serializeTicketQuery(query);
    expect(params.get("sort")).toBe("priority");
    expect(params.get("order")).toBe("asc");
    expect(params.get("page")).toBe("3");
  });
});
