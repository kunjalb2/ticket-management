import type { TicketPriority, TicketStatus } from "../../api/client";

export interface TicketListQuery {
  q: string;
  status?: TicketStatus;
  priority?: TicketPriority;
  category?: number;
  assignee?: number;
  team?: number;
  from: string;
  to: string;
  sort: "priority" | "created_at" | "updated_at";
  order: "asc" | "desc";
  page: number;
}

const VALID_STATUSES: TicketStatus[] = [
  "open",
  "pending_approval",
  "in_progress",
  "on_hold",
  "done",
  "rejected",
];

const VALID_PRIORITIES: TicketPriority[] = ["low", "medium", "high", "critical"];
const VALID_SORTS = ["priority", "created_at", "updated_at"] as const;
const VALID_ORDERS = ["asc", "desc"] as const;

export function parseTicketQuery(searchParams: URLSearchParams): TicketListQuery {
  const q = searchParams.get("q") ?? "";

  const rawStatus = searchParams.get("status");
  const status = VALID_STATUSES.includes(rawStatus as TicketStatus)
    ? (rawStatus as TicketStatus)
    : undefined;

  const rawPriority = searchParams.get("priority");
  const priority = VALID_PRIORITIES.includes(rawPriority as TicketPriority)
    ? (rawPriority as TicketPriority)
    : undefined;

  const rawCat = searchParams.get("category");
  const catNum = rawCat ? Number(rawCat) : NaN;
  const category = !isNaN(catNum) && catNum >= 1 ? catNum : undefined;

  const rawAssignee = searchParams.get("assignee");
  const assNum = rawAssignee ? Number(rawAssignee) : NaN;
  const assignee = !isNaN(assNum) && assNum >= 1 ? assNum : undefined;

  const rawTeam = searchParams.get("team");
  const teamNum = rawTeam ? Number(rawTeam) : NaN;
  const team = !isNaN(teamNum) && teamNum >= 1 ? teamNum : undefined;

  const from = searchParams.get("from") ?? "";
  const to = searchParams.get("to") ?? "";

  const rawSort = searchParams.get("sort");
  const sort = VALID_SORTS.includes(rawSort as any)
    ? (rawSort as (typeof VALID_SORTS)[number])
    : "created_at";

  const rawOrder = searchParams.get("order");
  const order = VALID_ORDERS.includes(rawOrder as any)
    ? (rawOrder as (typeof VALID_ORDERS)[number])
    : "desc";

  const rawPage = searchParams.get("page");
  const pageNum = rawPage ? Number(rawPage) : NaN;
  const page = !isNaN(pageNum) && pageNum >= 1 ? Math.floor(pageNum) : 1;

  return {
    q,
    status,
    priority,
    category,
    assignee,
    team,
    from,
    to,
    sort,
    order,
    page,
  };
}

export function serializeTicketQuery(query: TicketListQuery): URLSearchParams {
  const params = new URLSearchParams();

  if (query.q.trim()) {
    params.set("q", query.q.trim());
  }
  if (query.status) {
    params.set("status", query.status);
  }
  if (query.priority) {
    params.set("priority", query.priority);
  }
  if (query.category) {
    params.set("category", String(query.category));
  }
  if (query.assignee) {
    params.set("assignee", String(query.assignee));
  }
  if (query.team) {
    params.set("team", String(query.team));
  }
  if (query.from.trim()) {
    params.set("from", query.from.trim());
  }
  if (query.to.trim()) {
    params.set("to", query.to.trim());
  }
  if (query.sort && query.sort !== "created_at") {
    params.set("sort", query.sort);
  }
  if (query.order && query.order !== "desc") {
    params.set("order", query.order);
  }
  if (query.page && query.page > 1) {
    params.set("page", String(query.page));
  }

  return params;
}
