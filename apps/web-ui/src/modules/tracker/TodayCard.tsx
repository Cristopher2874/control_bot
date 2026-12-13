import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { TodayCardProps } from "../types";
import { useFetch } from "../useFetch";
import type { HabitState, TrackerToday } from "./types";

const MARK: Record<HabitState, string> = { yes: "✓", no: "✗", pending: "·" };

export function TrackerCard({ today, version, onSaved }: TodayCardProps) {
  const { data, error } = useFetch<TrackerToday>(`/tracker/today?day=${today.day}`, [version]);
  const [failure, setFailure] = useState<string | null>(null);
  const closed = today.state === "closed";

  async function check(key: string, value: boolean) {
    try {
      await api.post("/tracker/check", { key, value, day: today.day });
      setFailure(null);
      onSaved();
    } catch (e) {
      setFailure((e as Error).message);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Habits</CardTitle>
        {data && (
          <span className="text-2xl text-heading tabular-nums">
            {data.done}
            <span className="text-muted-foreground">/{data.total}</span>
          </span>
        )}
      </CardHeader>
      <CardContent>
        {error && <p className="text-sm text-destructive">{error}</p>}
        <ul className="divide-y divide-border">
          {data?.habits.map((h) => (
            <li key={h.key} className="flex min-h-11 items-center gap-3 py-2">
              <span
                className={cn(
                  "w-4 text-center",
                  h.state === "yes" && "text-heading",
                  h.state !== "yes" && "text-muted-foreground",
                )}
              >
                {MARK[h.state]}
              </span>
              <span className={cn("flex-1", h.state === "pending" && "text-muted-foreground")}>
                {h.label}
                {h.note && <span className="text-muted-foreground"> — {h.note}</span>}
              </span>
              {h.state === "pending" && !h.auto && !closed && (
                <span className="flex gap-2">
                  <Button size="sm" onClick={() => check(h.key, true)}>
                    Yes
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => check(h.key, false)}>
                    No
                  </Button>
                </span>
              )}
            </li>
          ))}
        </ul>
        {failure && <p className="mt-2 text-sm text-destructive">{failure}</p>}
      </CardContent>
    </Card>
  );
}
