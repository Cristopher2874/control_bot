import { Heatmap } from "@/components/Heatmap";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { Today } from "@/lib/api";
import { addDays, weekday } from "@/lib/dates";
import { useFetch } from "../useFetch";
import type { HeatDay, TrackerToday } from "./types";

export function HabitsPage() {
  const { data: today } = useFetch<Today>("/today");
  if (!today) return null;
  return <Habits today={today.day} />;
}

function Habits({ today }: { today: string }) {
  // 52 semanas atrás, retrocediendo al domingo: hasta 53 columnas.
  const back = addDays(today, -52 * 7);
  const start = addDays(back, -weekday(back));
  const heat = useFetch<HeatDay[]>(`/tracker/heatmap?start=${start}&end=${today}`);
  const status = useFetch<TrackerToday>(`/tracker/today?day=${today}`);
  const error = heat.error ?? status.error;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl sm:text-3xl">Habits</h1>
      {error && <p className="text-sm text-destructive">{error}</p>}
      <Card>
        <CardHeader>
          <CardTitle>Last year</CardTitle>
        </CardHeader>
        <CardContent>{heat.data && <Heatmap days={heat.data} />}</CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Current streaks</CardTitle>
        </CardHeader>
        <CardContent>
          <ul className="divide-y divide-border">
            {status.data?.habits.map((h) => (
              <li key={h.key} className="flex items-center justify-between py-2">
                <span>{h.label}</span>
                <span className="tabular-nums text-muted-foreground">
                  <span className={h.streak > 0 ? "text-heading" : undefined}>{h.streak}</span>
                  {h.streak === 1 ? " day" : " days"}
                </span>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>
    </div>
  );
}
