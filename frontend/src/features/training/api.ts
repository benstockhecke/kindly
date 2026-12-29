// The list of trainings (the contract: GET /api/v1/health/trainings, POST .../trainings/join and .../separate;
// server: src/health/api.py, data: src/health/trainings.py).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type TrainingList = components["schemas"]["TrainingList"];
export type TrainingRow = components["schemas"]["TrainingRow"];
export type TrainingLoad = components["schemas"]["TrainingLoad"];
export const TRAININGS_KEY = ["health", "trainings"] as const;

export function trainingsQuery() {
  return queryOptions({
    queryKey: TRAININGS_KEY,
    queryFn: () => unwrap(api.GET("/api/v1/health/trainings")),
    staleTime: 60 * 1000,
  });
}

/** Two entries count as one training from now on. */
export function joinTrainings(groups: number[][]) {
  return unwrap(api.POST("/api/v1/health/trainings/join", { body: { groups } }));
}

/** One recording is taken out of its training. */
export function separateRecording(record: number, members: number[]) {
  return unwrap(api.POST("/api/v1/health/trainings/separate", { body: { record, members } }));
}
