import { Card, CardContent } from "@/components/ui/card";
import { useFetch } from "../useFetch";
import { GoalRow } from "./GoalRow";
import { byTargetDate, type Goal } from "./types";

export function GoalsPage() {
  const { data, error } = useFetch<Goal[]>("/goals/");
  const goals = data ? [...data].sort(byTargetDate) : [];

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl">Goals</h1>
      {error && <p className="text-sm text-destructive">{error}</p>}
      {data && goals.length === 0 && (
        <p className="text-sm text-muted-foreground">No goals found in the vault's Projects/.</p>
      )}
      {goals.map((g) => (
        <Card key={g.id}>
          <CardContent className="pt-4">
            <GoalRow goal={g} />
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
