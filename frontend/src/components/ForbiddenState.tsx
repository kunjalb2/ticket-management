import { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ShieldAlert } from "lucide-react";

interface ForbiddenStateProps {
  title?: string;
  message?: string;
  backTo?: string;
  backLabel?: string;
  children?: ReactNode;
}

export function ForbiddenState({
  title = "Access Denied",
  message = "You do not have permission to view this ticket.",
  backTo = "/tickets",
  backLabel = "Back to Tickets",
  children,
}: ForbiddenStateProps) {
  return (
    <div
      className="flex flex-col items-center justify-center py-16 text-center"
      role="region"
      aria-label={title}
    >
      <div className="rounded-full bg-amber-100 p-3 text-amber-600">
        <ShieldAlert className="h-8 w-8" aria-hidden="true" />
      </div>
      <h2 className="mt-4 text-xl font-bold text-gray-800">{title}</h2>
      <p className="mt-2 text-sm text-gray-500">{message}</p>
      {backTo && (
        <Link
          to={backTo}
          className="mt-6 inline-flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          {backLabel}
        </Link>
      )}
      {children}
    </div>
  );
}
