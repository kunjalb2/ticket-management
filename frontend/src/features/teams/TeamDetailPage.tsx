import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, type Team } from "../../api/client";
import { NotFoundState } from "../../components/NotFoundState";
import { Card } from "../../components/ui/Card";
import { Button } from "../../components/ui/Button";
import { Skeleton } from "../../components/ui/Skeleton";

export default function TeamDetailPage() {
  const { id } = useParams<{ id: string }>();
  const teamId = id ? Number(id) : NaN;

  const { data: team, isLoading, isError } = useQuery({
    queryKey: ["teams", teamId],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/teams/{team_id}", {
        params: { path: { team_id: teamId } },
      });
      if (error) throw new Error("Team not found");
      return data as Team;
    },
    enabled: !isNaN(teamId),
  });

  if (isNaN(teamId) || isError) {
    return (
      <NotFoundState
        title="Team Not Found"
        message="The requested team does not exist or has been deleted."
        backTo="/teams"
        backLabel="Back to Teams"
      />
    );
  }

  if (isLoading || !team) {
    return (
      <div className="mx-auto max-w-2xl space-y-4 p-8">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-3/4" />
      </div>
    );
  }

  return (
    <Card elev="raised" className="mx-auto max-w-2xl">
      <div className="mb-4 flex items-center justify-between border-b border-gray-100 pb-4">
        <div>
          <h1 className="text-xl font-bold text-gray-900">{team.name}</h1>
          <p className="text-sm text-gray-500">Team #{team.id}</p>
        </div>
        <Link to="/teams">
          <Button variant="secondary" size="sm">
            Back to Teams
          </Button>
        </Link>
      </div>

      <div className="space-y-4 text-sm">
        <div>
          <span className="font-semibold text-gray-700">Description: </span>
          <span className="text-gray-600">{team.description || "—"}</span>
        </div>
        <div>
          <span className="font-semibold text-gray-700">Status: </span>
          <span
            className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${
              team.is_active
                ? "bg-green-100 text-green-800"
                : "bg-gray-100 text-gray-800"
            }`}
          >
            {team.is_active ? "Active" : "Inactive"}
          </span>
        </div>
      </div>
    </Card>
  );
}
