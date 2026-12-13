import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, type DayState } from "@/lib/api";
import type { TodayCardProps } from "../types";
import { useFetch } from "../useFetch";

interface Entry {
  id: string;
  time: string;
  value: string | number | boolean | null;
  note: string | null;
}

interface JournalDay {
  day: string;
  state: DayState;
  entries: Record<"wake" | "meal" | "idea" | "mood" | "note", Entry[]>;
}

export function JournalCard({ today, version, onSaved }: TodayCardProps) {
  const { data, error } = useFetch<JournalDay>(`/journal/day?day=${today.day}`, [version]);
  const [text, setText] = useState("");
  const [choosingMood, setChoosingMood] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const closed = today.state === "closed";

  async function log(key: string, extra: { value?: number; note?: string } = {}) {
    try {
      await api.post("/journal/log", { key, day: today.day, ...extra });
      setFailure(null);
      setChoosingMood(false);
      if (extra.note) setText("");
      onSaved();
    } catch (e) {
      setFailure((e as Error).message);
    }
  }

  const entries = data?.entries;
  const wake = entries?.wake[0];
  const mood = entries?.mood.at(-1);
  const note = text.trim() || undefined;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Journal</CardTitle>
        {mood && <span className="text-sm text-muted-foreground">mood {String(mood.value)}/5</span>}
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <p className="text-sm text-destructive">{error}</p>}
        {entries && (
          <dl className="grid grid-cols-[6rem_1fr] gap-x-4 gap-y-2 text-sm">
            <dt className="text-muted-foreground">Woke up</dt>
            <dd>{wake ? String(wake.value) : "—"}</dd>
            <dt className="text-muted-foreground">Meals</dt>
            <dd>
              {entries.meal.length === 0
                ? "—"
                : entries.meal.map((m) => (
                    <div key={m.id}>
                      <span className="tabular-nums text-muted-foreground">{m.time}</span>{" "}
                      {m.note ?? "meal"}
                    </div>
                  ))}
            </dd>
            <dt className="text-muted-foreground">Ideas</dt>
            <dd>
              {entries.idea.length === 0
                ? "—"
                : entries.idea.map((i) => <div key={i.id}>{i.note}</div>)}
            </dd>
          </dl>
        )}

        {!closed && (
          <div className="space-y-3 border-t border-border pt-4">
            <input
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Optional note for a meal, or an idea"
              className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            />
            <div className="flex flex-wrap gap-2">
              <Button size="sm" disabled={!!wake} onClick={() => log("wake")}>
                Woke up
              </Button>
              <Button size="sm" onClick={() => log("meal", { note })}>
                Meal
              </Button>
              <Button size="sm" disabled={!note} onClick={() => log("idea", { note })}>
                Idea
              </Button>
              <Button size="sm" onClick={() => setChoosingMood((v) => !v)}>
                Mood
              </Button>
            </div>
            {choosingMood && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                bad
                {[1, 2, 3, 4, 5].map((n) => (
                  <Button key={n} size="icon" onClick={() => log("mood", { value: n })}>
                    {n}
                  </Button>
                ))}
                great
              </div>
            )}
          </div>
        )}
        {failure && <p className="text-sm text-destructive">{failure}</p>}
      </CardContent>
    </Card>
  );
}
