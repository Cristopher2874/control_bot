import { shortDay } from "@/lib/dates";
import { cn } from "@/lib/utils";
import type { Goal } from "./types";

export function GoalRow({ goal }: { goal: Goal }) {
  const muted = goal.status !== "active";
  return (
    <div className={cn("space-y-1.5", muted && "opacity-60")}>
      <div className="flex items-baseline justify-between gap-4">
        <span className="text-heading">{goal.title}</span>
        <span className="tabular-nums text-sm text-muted-foreground">
          {goal.done}/{goal.total} · {goal.percent}%
        </span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-border">
        <div className="h-full rounded-full bg-heading" style={{ width: `${goal.percent}%` }} />
      </div>
      <div className="flex justify-between gap-4 text-xs text-muted-foreground">
        <span>{[goal.area, muted ? goal.status : null].filter(Boolean).join(" · ")}</span>
        <span>{goal.target_date ? `by ${shortDay(goal.target_date)}` : "no target date"}</span>
      </div>
    </div>
  );
}
