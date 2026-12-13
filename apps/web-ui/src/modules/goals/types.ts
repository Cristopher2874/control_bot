export type GoalStatus = "active" | "paused" | "done";

export interface Goal {
  id: string;
  title: string;
  status: GoalStatus;
  area: string | null;
  target_date: string | null;
  done: number;
  total: number;
  percent: number;
}

/** Activas primero; dentro de cada grupo, la fecha objetivo más cercana primero. */
export function byTargetDate(a: Goal, b: Goal): number {
  const rank = (g: Goal) => (g.status === "active" ? 0 : g.status === "paused" ? 1 : 2);
  if (rank(a) !== rank(b)) return rank(a) - rank(b);
  if (a.target_date === b.target_date) return a.title.localeCompare(b.title);
  if (a.target_date === null) return 1;
  if (b.target_date === null) return -1;
  return a.target_date.localeCompare(b.target_date);
}
