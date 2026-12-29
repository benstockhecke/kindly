// The recovery plan (the contract: /api/v1/recovery; server: src/recovery/api.py, logic: src/recovery/views.py:
// overview, note, plan_sections, save_plan).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Recovery = components["schemas"]["Recovery"];
export const RECOVERY_KEY = ["recovery"] as const;

export function recoveryQuery() {
  return queryOptions({ queryKey: [...RECOVERY_KEY, "overview"], queryFn: () => unwrap(api.GET("/api/v1/recovery")) });
}

export function noteToday(body: { used?: boolean; craving?: number }) {
  return unwrap(api.POST("/api/v1/recovery", { body }));
}

export function planQuery() {
  return queryOptions({ queryKey: [...RECOVERY_KEY, "plan"], queryFn: () => unwrap(api.GET("/api/v1/recovery/plan")) });
}

export function savePlan(sections: Record<string, string>) {
  return unwrap(api.PUT("/api/v1/recovery/plan", { body: { sections } }));
}
