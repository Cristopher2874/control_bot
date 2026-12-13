import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { TodayCardProps } from "../types";
import { useFetch } from "../useFetch";
import { GoalRow } from "./GoalRow";
import { byTargetDate, type Goal } from "./types";

/** Las 3 metas activas más cercanas a su fecha objetivo. */
export function GoalsCard({ version }: TodayCardProps) {
  const { data, error } = useFetch<Goal[]>("/goals/", [version]);
  const next = (data ?? []).filter((g) => g.status === "active").sort(byTargetDate).slice(0, 3);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Goals</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <p className="text-sm text-destructive">{error}</p>}
        {data && next.length === 0 && (
          <p className="text-sm text-muted-foreground">No active goals.</p>
        )}
        {next.map((g) => (
          <GoalRow key={g.id} goal={g} />
        ))}
      </CardContent>
    </Card>
  );
}
