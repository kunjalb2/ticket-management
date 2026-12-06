import { ReactNode } from "react";
import { Link } from "react-router-dom";
import { AlertCircle } from "lucide-react";

interface NotFoundStateProps {
  title?: string;
  message?: string;
  backTo?: string;
  backLabel?: string;
  children?: ReactNode;
}

export function NotFoundState({
  title = "Page Not Found",
  message = "The requested item or page could not be found.",
  backTo = "/dashboard",
  backLabel = "Back to safety",
  children,
}: NotFoundStateProps) {
  return (
    <div
      className="flex flex-col items-center justify-center py-16 text-center"
      role="region"
      aria-label={title}
    >
      <div className="rounded-full bg-red-100 p-3 text-red-600">
        <AlertCircle className="h-8 w-8" aria-hidden="true" />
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
