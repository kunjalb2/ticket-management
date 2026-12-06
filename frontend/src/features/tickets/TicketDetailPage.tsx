import { useParams, useNavigate } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import { useTicket } from "./hooks";
import TicketDetail from "./TicketDetail";
import { NotFoundState } from "../../components/NotFoundState";
import { ForbiddenState } from "../../components/ForbiddenState";
import { ApiError } from "../../api/client";

export default function TicketDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const ticketId = id ? Number(id) : NaN;

  const ticketQuery = useTicket(isNaN(ticketId) ? null : ticketId);

  if (ticketQuery.isLoading) {
    return <p className="p-8 text-gray-500">Loading ticket…</p>;
  }

  const isForbidden =
    (ticketQuery.error instanceof ApiError && ticketQuery.error.status === 403) ||
    (ticketQuery.error as any)?.status === 403 ||
    (ticketQuery.error as Error)?.message?.toLowerCase().includes("permission");

  if (isForbidden) {
    return (
      <ForbiddenState
        title="Access Denied"
        message="You do not have permission to view this ticket."
        backTo="/tickets"
        backLabel="Back to Tickets"
      />
    );
  }

  if (isNaN(ticketId) || ticketQuery.isError || !ticketQuery.data) {
    return (
      <NotFoundState
        title="Ticket Not Found"
        message="The requested ticket could not be found."
        backTo="/tickets"
        backLabel="Back to Tickets"
      />
    );
  }

  if (!user) {
    return null;
  }

  return (
    <TicketDetail
      ticketId={ticketId}
      user={user}
      onBack={() => navigate("/tickets")}
    />
  );
}
