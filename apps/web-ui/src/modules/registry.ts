import type { ActiveModule } from "@/lib/api";
import { goals } from "./goals";
import { journal } from "./journal";
import { tracker } from "./tracker";
import type { FrontModule } from "./types";

// Todos los módulos que el front sabe mostrar, en el orden de la página.
const KNOWN: FrontModule[] = [tracker, journal, goals];

/** Solo los que el backend tiene activos: quitar uno en app.yaml lo quita del front. */
export function activeModules(active: ActiveModule[]): FrontModule[] {
  const names = new Set(active.map((m) => m.name));
  return KNOWN.filter((m) => names.has(m.name));
}
