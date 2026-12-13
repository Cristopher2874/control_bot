import type { FrontModule } from "../types";
import { GoalsCard } from "./GoalsCard";
import { GoalsPage } from "./GoalsPage";

export const goals: FrontModule = {
  name: "goals",
  label: "goals",
  path: "/goals",
  Page: GoalsPage,
  TodayCard: GoalsCard,
};
