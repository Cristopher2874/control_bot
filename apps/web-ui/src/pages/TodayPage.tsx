import { useState } from "react";
import type { Today } from "@/lib/api";
import { longDay } from "@/lib/dates";
import type { FrontModule } from "@/modules/types";
import { useFetch } from "@/modules/useFetch";

const STATE_LABEL = { open: null, postponed: "postponed", closed: "closed" } as const;

export function TodayPage({ modules }: { modules: FrontModule[] }) {
  const [version, setVersion] = useState(0);
  const { data: today, error } = useFetch<Today>("/today", [version]);
  const onSaved = () => setVersion((v) => v + 1);

  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!today) return null;
  const badge = STATE_LABEL[today.state];

  return (
    <div className="space-y-6">
      <div className="flex items-baseline justify-between gap-4">
        <h1 className="text-2xl sm:text-3xl">{longDay(today.day)}</h1>
        {badge && <span className="text-sm text-muted-foreground">{badge}</span>}
      </div>
      {modules.map(
        (m) => m.TodayCard && <m.TodayCard key={m.name} today={today} version={version} onSaved={onSaved} />,
      )}
    </div>
  );
}
