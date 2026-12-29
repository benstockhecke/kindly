// The shift plan (the contract: /api/v1/shifts; server: src/shifts/api.py, logic: src/shifts/views.py: plan, act).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Plan = components["schemas"]["ShiftPlan"];
export const SHIFTS_KEY = ["shifts"] as const;

export function planQuery() {
  return queryOptions({ queryKey: SHIFTS_KEY, queryFn: () => unwrap(api.GET("/api/v1/shifts")) });
}

export function saveShifts(days: Record<string, string>) {
  return unwrap(api.PUT("/api/v1/shifts", { body: { days } }));
}

export function fillRotation(pattern: string, start: string, weeks: number) {
  return unwrap(api.POST("/api/v1/shifts/rotation", { body: { pattern, start, weeks } }));
}
