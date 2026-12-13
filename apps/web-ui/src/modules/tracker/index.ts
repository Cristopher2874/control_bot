import type { FrontModule } from "../types";
import { HabitsPage } from "./HabitsPage";
import { TrackerCard } from "./TodayCard";

export const tracker: FrontModule = {
  name: "tracker",
  label: "habits",
  path: "/habits",
  Page: HabitsPage,
  TodayCard: TrackerCard,
};
