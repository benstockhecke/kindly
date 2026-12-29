// Stress and the short exercises (the contract: /api/v1/mind; server: src/mind/api.py, logic:
// src/mind/stress_views.py: stress_data, exercises_data, exercise_data, save_practice).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Stress = components["schemas"]["StressPage"];
export type Exercise = components["schemas"]["ExerciseDetail"];
export const STRESS_KEY = ["mind", "stress"] as const;

export function stressQuery() {
  return queryOptions({ queryKey: STRESS_KEY, queryFn: () => unwrap(api.GET("/api/v1/mind/stress")) });
}

export function exercisesQuery() {
  return queryOptions({
    queryKey: ["mind", "calm"],
    queryFn: () => unwrap(api.GET("/api/v1/mind/calm")),
    staleTime: 60 * 60 * 1000,
  });
}

export function exerciseQuery(key: string) {
  return queryOptions({
    queryKey: ["mind", "calm", key],
    queryFn: () => unwrap(api.GET("/api/v1/mind/calm/{key}", { params: { path: { key } } })),
    staleTime: 60 * 60 * 1000, // the exercises change with a release
  });
}

/** How stressed right now, and where it comes from: an entry of the diary. */
export function checkIn(key: string, value: number, context: string[]) {
  return unwrap(
    api.POST("/api/v1/mind/moment", {
      body: { ratings: { [key]: value }, context } as components["schemas"]["Moment"],
    }),
  );
}

export function practised(key: string, minutes: number, before: number | null, after: number | null) {
  return unwrap(api.POST("/api/v1/mind/calm/{key}", { params: { path: { key } }, body: { minutes, before, after } }));
}
