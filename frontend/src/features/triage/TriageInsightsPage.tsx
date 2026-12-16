import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { BarChart3 } from "lucide-react";
import { api, type TriageCategoryOverride } from "../../api/client";
import { Card } from "../../components/ui/Card";
import { EmptyState } from "../../components/ui/EmptyState";
import { SkeletonCards } from "../../components/ui/Skeleton";
import { DataTable, type Column } from "../../components/ui/DataTable";
import { formatCount } from "../../lib/format";

/**
 * Leader-scoped triage suggestion accuracy (feature 015, US4 / T031).
 * Read-only aggregates over the immutable `triage_suggestion_outcomes`
 * audit trail, scoped server-side to the viewer's ticket visibility.
 */
export default function TriageInsightsPage() {
  const insights = useQuery({
    queryKey: ["triage", "insights"],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/tickets/triage-insights");
      if (error) throw new Error("Failed to load triage insights");
      return data;
    },
  });

  if (insights.isLoading) {
    return (
      <div className="mx-auto max-w-4xl">
        <h1 className="mb-4 text-xl font-bold text-gray-900">
          Triage Insights
        </h1>
        <SkeletonCards count={3} />
      </div>
    );
  }

  if (insights.isError || !insights.data) {
    return (
      <div className="mx-auto max-w-4xl">
        <EmptyState
          icon={BarChart3}
          title="Insights unavailable"
          message="Could not load triage insights. Please try again later."
        />
      </div>
    );
  }

  const { total, applied, overridden, unused, category_overrides } =
    insights.data;

  const tiles = [
    { label: "Applied", value: applied, hint: "submitted as suggested" },
    { label: "Overridden", value: overridden, hint: "applied, then changed" },
    { label: "Unused", value: unused, hint: "shown but ignored" },
    { label: "Total recorded", value: total, hint: "suggestion-led tickets" },
  ];

  return (
    <div className="mx-auto max-w-4xl">
      <div className="mb-6 flex items-center justify-between border-b pb-4">
        <h1 className="text-xl font-bold text-gray-900">Triage Insights</h1>
        <Link to="/dashboard" className="text-sm text-gray-500 hover:text-gray-700">
          Back to Dashboard
        </Link>
      </div>

      <div className="mb-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        {tiles.map((tile) => (
          <Card key={tile.label} className="p-4">
            <p className="text-xs font-medium uppercase tracking-wide text-gray-500">
              {tile.label}
            </p>
            <p
              data-testid={`triage-tile-${tile.label.toLowerCase().replace(" ", "-")}`}
              className="mt-1 text-2xl font-bold text-gray-900"
            >
              {formatCount(tile.value)}
            </p>
            <p className="mt-1 text-xs text-gray-400">{tile.hint}</p>
          </Card>
        ))}
      </div>

      <h2 className="mb-2 text-sm font-semibold text-gray-700">
        Category overrides
      </h2>
      {category_overrides.length === 0 ? (
        <EmptyState
          icon={BarChart3}
          title="No overrides yet"
          message="When users change a suggested category before submitting, the most frequent pairs appear here."
        />
      ) : (
        <DataTable<TriageCategoryOverride>
          columns={
            [
              {
                key: "from",
                header: "Suggested",
                render: (row) =>
                  row.from_category_name ?? `#${row.from_category_id}`,
              },
              {
                key: "to",
                header: "Submitted as",
                render: (row) => row.to_category_name,
              },
              {
                key: "count",
                header: "Times overridden",
                align: "right",
                render: (row) => formatCount(row.count),
              },
            ] satisfies Column<TriageCategoryOverride>[]
          }
          rows={category_overrides}
        />
      )}
    </div>
  );
}
