import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import type { Priority, Status } from "@/lib/types";

const PRIORITY_STYLES: Record<Priority, string> = {
  Low: "border-emerald-200 bg-emerald-50 text-emerald-800",
  Medium: "border-amber-200 bg-amber-50 text-amber-800",
  High: "border-red-200 bg-red-50 text-red-800",
};

const STATUS_STYLES: Record<Status, string> = {
  Pending: "border-slate-200 bg-slate-50 text-slate-700",
  "In Progress": "border-indigo-200 bg-indigo-50 text-indigo-800",
  Completed: "border-emerald-200 bg-emerald-50 text-emerald-800",
};

export function PriorityBadge({ priority }: { priority: Priority }) {
  return (
    <Badge variant="outline" className={cn(PRIORITY_STYLES[priority])}>
      {priority}
    </Badge>
  );
}

export function StatusBadge({ status }: { status: Status }) {
  return (
    <Badge variant="outline" className={cn(STATUS_STYLES[status])}>
      {status}
    </Badge>
  );
}

export function CategoryBadge({ category }: { category: string | null }) {
  return <Badge variant="secondary">{category ?? "Uncategorized"}</Badge>;
}
