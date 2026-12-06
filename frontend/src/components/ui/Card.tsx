import type { HTMLAttributes, ReactNode } from "react";

export interface CardProps extends Omit<HTMLAttributes<HTMLDivElement>, "title"> {
  elev?: "flat" | "raised";
  title?: ReactNode;
  actions?: ReactNode;
  children?: ReactNode;
  headerClassName?: string;
  bodyClassName?: string;
}

export function Card({
  elev = "flat",
  title,
  actions,
  children,
  className = "",
  headerClassName = "",
  bodyClassName = "",
  ...rest
}: CardProps) {
  const elevClass =
    elev === "raised"
      ? "bg-white rounded-lg shadow border border-gray-100"
      : "bg-white rounded-lg border border-gray-200";

  const hasHeader = Boolean(title || actions);

  return (
    <div className={`${elevClass} ${className}`} {...rest}>
      {hasHeader && (
        <div
          className={`flex items-center justify-between border-b border-gray-100 px-4 py-3 sm:px-6 ${headerClassName}`}
        >
          {title && (
            typeof title === "string" ? (
              <h3 className="text-base font-semibold text-gray-900">{title}</h3>
            ) : (
              title
            )
          )}
          {actions && <div>{actions}</div>}
        </div>
      )}
      <div className={hasHeader ? `p-4 sm:p-6 ${bodyClassName}` : bodyClassName}>
        {children}
      </div>
    </div>
  );
}

export default Card;
