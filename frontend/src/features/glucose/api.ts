// The glucose course (the contract: /api/v1/glucose; server: src/glucose/api.py, logic: src/glucose/views.py:
// course, save_target).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Course = components["schemas"]["GlucoseCourse"];
export const GLUCOSE_KEY = ["glucose"] as const;

export function courseQuery() {
  return queryOptions({ queryKey: GLUCOSE_KEY, queryFn: () => unwrap(api.GET("/api/v1/glucose")) });
}

export function saveRange(low: string, high: string) {
  return unwrap(api.PUT("/api/v1/glucose/range", { body: { low, high } }));
}
