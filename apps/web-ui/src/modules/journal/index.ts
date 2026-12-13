import type { FrontModule } from "../types";
import { JournalCard } from "./JournalCard";

export const journal: FrontModule = {
  name: "journal",
  label: "journal",
  TodayCard: JournalCard,
};
