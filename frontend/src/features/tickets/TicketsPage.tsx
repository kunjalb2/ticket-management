import { useState, useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import {
  api,
  type Ticket,
  type TicketPriority,
  type TicketStatus,
  type UserPublic,
} from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { useTickets, type TicketListParams } from "./hooks";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { FilterBar } from "../../components/ui/FilterBar";
import { Pagination } from "../../components/ui/Pagination";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { SkeletonTable } from "../../components/ui/Skeleton";
import {
  parseTicketQuery,
  serializeTicketQuery,
  type TicketListQuery,
} from "./queryState";
import { Ticket as TicketIcon } from "lucide-react";

const STATUSES: TicketStatus[] = [
  "open",
  "pending_approval",
  "in_progress",
  "on_hold",
  "done",
  "rejected",
];

const PRIORITIES: TicketPriority[] = ["low", "medium", "high", "critical"];

function useActiveCategories() {
  return useQuery({
    queryKey: ["categories", "active"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/categories");
      if (error) return [];
      return (data ?? []).filter((c) => c.is_active);
    },
  });
}

function useTeams(user: UserPublic | null | undefined) {
  return useQuery({
    queryKey: ["teams", "for-tickets"],
    queryFn: async () => {
      if (!user) return [];
      if (user.role === "super_admin") {
        const { data, error } = await api.GET("/api/teams");
        if (error) return [];
        return data ?? [];
      }
      return user.team ? [user.team] : [];
    },
  });
}

function useMemberOptions(user: UserPublic | null | undefined) {
  return useQuery({
    queryKey: ["members", "for-tickets"],
    queryFn: async () => {
      if (!user) return [];
      if (user.role === "super_admin") {
        const { data, error } = await api.GET("/api/users");
        if (error) return [];
        return (data ?? []).map((u) => ({ id: u.id, full_name: u.full_name }));
      }
      if (user.role === "team_leader" && user.team) {
        const { data, error } = await api.GET("/api/teams/{team_id}/members", {
          params: { path: { team_id: user.team.id } },
        });
        if (!error && data) {
          return data.map((m) => ({ id: m.id, full_name: m.full_name }));
        }
      }
      return [{ id: user.id, full_name: user.full_name }];
    },
  });
}

export default function TicketsPage({ user: userProp }: { user?: UserPublic } = {}) {
  const { user: authUser } = useAuth();
  const user = userProp ?? authUser;
  const [searchParams, setSearchParams] = useSearchParams();

  // Initialize from URL search params
  const initialQuery = parseTicketQuery(searchParams);

  const [q, setQ] = useState(initialQuery.q);
  const [statusFilter, setStatusFilter] = useState<TicketStatus | "">(initialQuery.status ?? "");
  const [priorityFilter, setPriorityFilter] = useState<TicketPriority | "">(initialQuery.priority ?? "");
  const [categoryFilter, setCategoryFilter] = useState(initialQuery.category ? String(initialQuery.category) : "");
  const [assignedTo, setAssignedTo] = useState(initialQuery.assignee ? String(initialQuery.assignee) : "");
  const [teamFilter, setTeamFilter] = useState(initialQuery.team ? String(initialQuery.team) : "");
  const [createdFrom, setCreatedFrom] = useState(initialQuery.from);
  const [createdTo, setCreatedTo] = useState(initialQuery.to);
  const [sort, setSort] = useState<NonNullable<TicketListParams["sort"]>>(initialQuery.sort);
  const [order, setOrder] = useState<NonNullable<TicketListParams["order"]>>(initialQuery.order);
  const [page, setPage] = useState(initialQuery.page);

  // Sync to URL
  useEffect(() => {
    const currentQuery: TicketListQuery = {
      q,
      status: statusFilter || undefined,
      priority: priorityFilter || undefined,
      category: categoryFilter ? Number(categoryFilter) : undefined,
      assignee: assignedTo ? Number(assignedTo) : undefined,
      team: teamFilter ? Number(teamFilter) : undefined,
      from: createdFrom,
      to: createdTo,
      sort,
      order,
      page,
    };
    const nextParams = serializeTicketQuery(currentQuery);
    if (nextParams.toString() !== searchParams.toString()) {
      setSearchParams(nextParams, { replace: true });
    }
  }, [
    q,
    statusFilter,
    priorityFilter,
    categoryFilter,
    assignedTo,
    teamFilter,
    createdFrom,
    createdTo,
    sort,
    order,
    page,
    searchParams,
    setSearchParams,
  ]);

  if (!user) return null;

  const sorted = sort !== "created_at" || order !== "desc";
  const apiParams: TicketListParams = {
    ...(q.trim() ? { q: q.trim() } : {}),
    ...(statusFilter ? { status: statusFilter } : {}),
    ...(priorityFilter ? { priority: priorityFilter } : {}),
    ...(categoryFilter ? { category_id: Number(categoryFilter) } : {}),
    ...(assignedTo ? { assigned_to: Number(assignedTo) } : {}),
    ...(teamFilter ? { team_id: Number(teamFilter) } : {}),
    ...(createdFrom ? { created_from: createdFrom } : {}),
    ...(createdTo ? { created_to: createdTo } : {}),
    ...(sorted ? { sort, order } : {}),
  };

  const activeFilters: string[] = [
    ...(q.trim() ? [`search: "${q.trim()}"`] : []),
    ...(statusFilter ? [`status: ${statusFilter}`] : []),
    ...(priorityFilter ? [`priority: ${priorityFilter}`] : []),
    ...(categoryFilter ? [`category`] : []),
    ...(assignedTo ? [`assigned member`] : []),
    ...(teamFilter ? [`team`] : []),
    ...(createdFrom ? [`from ${createdFrom}`] : []),
    ...(createdTo ? [`to ${createdTo}`] : []),
  ];
  const hasFilters = activeFilters.length > 0;

  function clearFilters() {
    setQ("");
    setStatusFilter("");
    setPriorityFilter("");
    setCategoryFilter("");
    setAssignedTo("");
    setTeamFilter("");
    setCreatedFrom("");
    setCreatedTo("");
    setSort("created_at");
    setOrder("desc");
    setPage(1);
    setSearchParams(new URLSearchParams(), { replace: true });
  }

  const tickets = useTickets(apiParams);
  const categories = useActiveCategories();
  const teams = useTeams(user);
  const memberOptions = useMemberOptions(user);

  const allTickets: Ticket[] = tickets.data ?? [];
  const pageSize = 20;
  const total = allTickets.length;
  const paginatedTickets = allTickets.slice((page - 1) * pageSize, page * pageSize);

  const columns: Column<Ticket>[] = [
    {
      key: "id",
      header: "ID",
      render: (t) => <span className="font-mono text-xs text-gray-500">#{t.id}</span>,
    },
    {
      key: "description",
      header: "Description",
      render: (t) => (
        <div>
          <Link
            to={`/tickets/${t.id}`}
            className="font-medium text-gray-900 hover:text-blue-600 hover:underline"
          >
            {t.description}
          </Link>
          <div className="text-xs text-gray-500">
            {t.category.name} · by {t.created_by.full_name}
          </div>
        </div>
      ),
    },
    {
      key: "priority",
      header: "Priority",
      render: (t) => <Badge kind="priority" value={t.priority} />,
    },
    {
      key: "status",
      header: "Status",
      render: (t) => <Badge kind="status" value={t.status} />,
    },
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Tickets</h1>
          <p className="text-sm text-gray-500">Track and manage support tickets</p>
        </div>
        <Link to="/tickets/new">
          <Button variant="primary">New Ticket</Button>
        </Link>
      </div>

      {/* Grouped Collapsible Filter Bar */}
      <FilterBar activeCount={activeFilters.length} onClearAll={clearFilters}>
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-gray-600 mb-1">
                Search
              </label>
              <input
                aria-label="Search tickets"
                placeholder="Search by ID or description…"
                value={q}
                onChange={(e) => {
                  setQ(e.target.value);
                  setPage(1);
                }}
                className="w-full rounded border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-600 mb-1">
                Status
              </label>
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value as TicketStatus | "");
                  setPage(1);
                }}
                className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="">All statuses</option>
                {STATUSES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-600 mb-1">
                Priority
              </label>
              <select
                aria-label="Filter by priority"
                value={priorityFilter}
                onChange={(e) => {
                  setPriorityFilter(e.target.value as TicketPriority | "");
                  setPage(1);
                }}
                className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="">All priorities</option>
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-xs font-semibold text-gray-600 mb-1">
                Category
              </label>
              <select
                aria-label="Filter by category"
                value={categoryFilter}
                onChange={(e) => {
                  setCategoryFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="">All categories</option>
                {(categories.data ?? []).map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-600 mb-1">
                Assignee
              </label>
              <select
                aria-label="Filter by assignee"
                value={assignedTo}
                onChange={(e) => {
                  setAssignedTo(e.target.value);
                  setPage(1);
                }}
                className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="">All assignees</option>
                {(memberOptions.data ?? []).map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.full_name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-600 mb-1">
                Team
              </label>
              <select
                aria-label="Filter by team"
                value={teamFilter}
                onChange={(e) => {
                  setTeamFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full rounded border border-gray-300 px-2 py-1.5 text-sm focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
              >
                <option value="">All teams</option>
                {(teams.data ?? []).map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-gray-600 mb-1">
                Date Range
              </label>
              <div className="flex gap-2">
                <input
                  type="date"
                  aria-label="Created from"
                  value={createdFrom}
                  onChange={(e) => {
                    setCreatedFrom(e.target.value);
                    setPage(1);
                  }}
                  className="w-1/2 rounded border border-gray-300 px-2 py-1 text-xs focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
                />
                <input
                  type="date"
                  aria-label="Created to"
                  value={createdTo}
                  onChange={(e) => {
                    setCreatedTo(e.target.value);
                    setPage(1);
                  }}
                  className="w-1/2 rounded border border-gray-300 px-2 py-1 text-xs focus:border-blue-500 focus:outline-hidden focus:ring-1 focus:ring-blue-500"
                />
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-gray-100 pt-3">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-gray-500">Sort by:</span>
              <select
                aria-label="Sort by"
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value as NonNullable<TicketListParams["sort"]>);
                  setPage(1);
                }}
                className="rounded border border-gray-300 px-2 py-1 text-xs"
              >
                <option value="created_at">Date Created</option>
                <option value="priority">Priority</option>
                <option value="updated_at">Date Updated</option>
              </select>
              <select
                aria-label="Sort order"
                value={order}
                onChange={(e) => {
                  setOrder(e.target.value as NonNullable<TicketListParams["order"]>);
                  setPage(1);
                }}
                className="rounded border border-gray-300 px-2 py-1 text-xs"
              >
                <option value="desc">Descending</option>
                <option value="asc">Ascending</option>
              </select>
            </div>

            {hasFilters && (
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-xs text-gray-500">Active filters:</span>
                {activeFilters.map((af) => (
                  <span
                    key={af}
                    className="rounded bg-blue-50 px-2 py-0.5 text-xs font-medium text-blue-700"
                  >
                    {af}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      </FilterBar>

      {/* Loading state */}
      {tickets.isLoading && <SkeletonTable rows={5} columns={4} />}

      {/* Empty State when no match */}
      {!tickets.isLoading && allTickets.length === 0 && (
        <div className="rounded-lg border border-gray-200 bg-white p-8 text-center text-sm text-gray-500 shadow-xs">
          <p className="font-semibold text-gray-800">
            {hasFilters ? "No tickets match your filters." : "No tickets found."}
          </p>
          {hasFilters && (
            <div className="mt-3">
              <button
                type="button"
                onClick={clearFilters}
                className="rounded border border-gray-300 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
              >
                Clear filters
              </button>
            </div>
          )}
        </div>
      )}

      {/* Data Table and Pagination */}
      {!tickets.isLoading && allTickets.length > 0 && (
        <div>
          <DataTable
            columns={columns}
            rows={paginatedTickets}
            rowAction={(t) => (
              <Link to={`/tickets/${t.id}`} aria-label={`View ticket #${t.id}`}>
                <Button size="sm" variant="secondary" aria-label={`View ticket #${t.id}`}>
                  View
                </Button>
              </Link>
            )}
            emptyState={{
              icon: TicketIcon,
              title: "No tickets found",
            }}
          />
          <Pagination
            page={page}
            pageSize={pageSize}
            total={total}
            onPageChange={(newPage) => setPage(newPage)}
          />
        </div>
      )}
    </div>
  );
}
