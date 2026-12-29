// The reading pages of "My data": habits, meals, all own entries (the contract: GET /api/v1/health/habits,
// /health/meals/{day}, /health/entries; server: src/health/api.py).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Habits = components["schemas"]["Habits"];
export type MealsDay = components["schemas"]["MealsDay"];
export type Nutrients = components["schemas"]["Nutrients"];
export type Journal = components["schemas"]["Journal"];

export function habitsQuery() {
  return queryOptions({ queryKey: ["health", "habits"], queryFn: () => unwrap(api.GET("/api/v1/health/habits")) });
}

export function mealsQuery(day: string) {
  return queryOptions({
    queryKey: ["health", "meals", day],
    queryFn: () => unwrap(api.GET("/api/v1/health/meals/{day}", { params: { path: { day } } })),
    staleTime: 60 * 1000,
  });
}

export function entriesQuery(until: string | null, kind: string | null) {
  return queryOptions({
    queryKey: ["health", "entries", until, kind],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/health/entries", {
          params: { query: { ...(until ? { until } : {}), ...(kind ? { kind } : {}) } },
        }),
      ),
  });
}
