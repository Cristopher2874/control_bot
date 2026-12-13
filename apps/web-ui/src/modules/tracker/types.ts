import type { DayState } from "@/lib/api";

export type HabitState = "yes" | "no" | "pending";

export interface HabitStatus {
  key: string;
  label: string;
  state: HabitState;
  note: string | null;
  auto: boolean;
  streak: number;
}

export interface TrackerToday {
  day: string;
  state: DayState;
  done: number;
  total: number;
  habits: HabitStatus[];
}

export interface HeatDay {
  day: string;
  done: number;
  total: number;
  ratio: number;
}
