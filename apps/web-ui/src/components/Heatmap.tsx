import { useEffect, useRef, useState } from "react";
import { parseDay, shortDay } from "@/lib/dates";
import type { HeatDay } from "@/modules/tracker/types";

/** Cinco tonos según la proporción del día. */
function level(day: HeatDay): number {
  if (day.total === 0 || day.ratio === 0) return 0;
  if (day.ratio <= 0.25) return 1;
  if (day.ratio <= 0.5) return 2;
  if (day.ratio < 1) return 3;
  return 4;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/**
 * Grilla estilo GitHub: una columna por semana (domingo arriba), sin librería.
 * ``days`` empieza en domingo y es continuo hasta hoy.
 */
export function Heatmap({ days }: { days: HeatDay[] }) {
  const [hover, setHover] = useState<HeatDay | null>(null);
  const scroller = useRef<HTMLDivElement>(null);
  // En pantallas angostas, arranca mostrando las semanas recientes.
  useEffect(() => {
    const el = scroller.current;
    if (el) el.scrollLeft = el.scrollWidth;
  }, [days.length]);
  const weeks = Math.ceil(days.length / 7);

  // Etiqueta de mes sobre la semana donde empieza cada mes.
  const months: (string | null)[] = Array.from({ length: weeks }, (_, w) => {
    const week = days.slice(w * 7, w * 7 + 7);
    const first = week.find((d) => parseDay(d.day).getUTCDate() === 1);
    return first ? MONTHS[parseDay(first.day).getUTCMonth()] : null;
  });

  return (
    <div>
      <div ref={scroller} className="heatmap-scroll overflow-x-auto pb-2">
        <div
          className="grid w-max gap-[2px]"
          style={{ gridTemplateColumns: `repeat(${weeks}, 9px)` }}
        >
          {months.map((m, w) => (
            <span key={`m${w}`} className="h-4 overflow-visible whitespace-nowrap text-[10px] leading-4 text-muted-foreground">
              {m}
            </span>
          ))}
        </div>
        <div
          className="grid w-max grid-flow-col gap-[2px]"
          style={{ gridTemplateRows: "repeat(7, 9px)", gridAutoColumns: "9px" }}
          onMouseLeave={() => setHover(null)}
        >
          {days.map((d) => (
            <div
              key={d.day}
              title={`${shortDay(d.day)} · ${d.done}/${d.total}`}
              onMouseEnter={() => setHover(d)}
              className="rounded-[2px]"
              style={{ background: `var(--heat-${level(d)})` }}
            />
          ))}
        </div>
      </div>
      <div className="mt-3 flex items-center justify-between text-xs text-muted-foreground">
        <span className="tabular-nums">
          {hover ? `${shortDay(hover.day)} · ${hover.done}/${hover.total}` : "\u00a0"}
        </span>
        <span className="flex items-center gap-[3px]">
          less
          {[0, 1, 2, 3, 4].map((n) => (
            <span
              key={n}
              className="inline-block h-[9px] w-[9px] rounded-[2px]"
              style={{ background: `var(--heat-${n})` }}
            />
          ))}
          more
        </span>
      </div>
    </div>
  );
}
