// "Energy and strain" (the contract: /api/v1/energy; server: src/energy/api.py, logic: src/energy/views.py:
// pacing, act).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Pacing = components["schemas"]["EnergyPacing"];
export const ENERGY_KEY = ["energy"] as const;

export function pacingQuery() {
  return queryOptions({ queryKey: ENERGY_KEY, queryFn: () => unwrap(api.GET("/api/v1/energy")) });
}

export function noteEnergy(energy: number) {
  return unwrap(api.POST("/api/v1/energy", { body: { energy } }));
}

export function saveLimit(limit: number) {
  return unwrap(api.PUT("/api/v1/energy/limit", { body: { limit } }));
}
