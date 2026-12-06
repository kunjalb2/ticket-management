import type { ReactNode } from "react";
import type { TicketPriority, TicketStatus } from "../../api/client";
import {
  CircleDot,
  Clock,
  PlayCircle,
  PauseCircle,
  CheckCircle2,
  XCircle,
  AlertOctagon,
  AlertTriangle,
  MinusCircle,
  ArrowDown,
  HelpCircle,
  type LucideIcon,
} from "lucide-react";

export type BadgeKind = "status" | "priority";

interface BadgeConfig {
  label: string;
  icon: LucideIcon;
  color: string;
}

const STATUS_MAP: Record<TicketStatus, BadgeConfig> = {
  open: {
    label: "Open",
    icon: CircleDot,
    color: "bg-blue-50 text-blue-700 border-blue-200",
  },
  pending_approval: {
    label: "Pending Approval",
    icon: Clock,
    color: "bg-purple-50 text-purple-700 border-purple-200",
  },
  in_progress: {
    label: "In Progress",
    icon: PlayCircle,
    color: "bg-indigo-50 text-indigo-700 border-indigo-200",
  },
  on_hold: {
    label: "On Hold",
    icon: PauseCircle,
    color: "bg-amber-50 text-amber-700 border-amber-200",
  },
  done: {
    label: "Done",
    icon: CheckCircle2,
    color: "bg-green-50 text-green-700 border-green-200",
  },
  rejected: {
    label: "Rejected",
    icon: XCircle,
    color: "bg-red-50 text-red-700 border-red-200",
  },
};

const PRIORITY_MAP: Record<TicketPriority, BadgeConfig> = {
  critical: {
    label: "Critical",
    icon: AlertOctagon,
    color: "bg-red-50 text-red-700 border-red-200",
  },
  high: {
    label: "High",
    icon: AlertTriangle,
    color: "bg-orange-50 text-orange-700 border-orange-200",
  },
  medium: {
    label: "Medium",
    icon: MinusCircle,
    color: "bg-amber-50 text-amber-700 border-amber-200",
  },
  low: {
    label: "Low",
    icon: ArrowDown,
    color: "bg-slate-50 text-slate-700 border-slate-200",
  },
};

export interface BadgeProps {
  kind: "status" | "priority";
  value: TicketStatus | TicketPriority | string;
  className?: string;
  children?: ReactNode;
}

export function Badge({ kind, value, className = "", children }: BadgeProps) {
  let config: BadgeConfig | undefined;

  if (kind === "status") {
    config = STATUS_MAP[value as TicketStatus];
  } else if (kind === "priority") {
    config = PRIORITY_MAP[value as TicketPriority];
  }

  if (!config) {
    config = {
      label: String(value),
      icon: HelpCircle,
      color: "bg-gray-100 text-gray-700 border-gray-300",
    };
  }

  const Icon = config.icon;

  return (
    <span
      role="status"
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${config.color} ${className}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{children ?? config.label}</span>
    </span>
  );
}

export default Badge;
