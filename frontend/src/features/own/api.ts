// Manual entries (the contract: GET/POST /api/v1/health/own, DELETE /api/v1/health/own/{pk}; server:
// src/health/api.py, logic: src/health/views.py: own_sections, save_own, own_rows, drop_own).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type OwnEntries = components["schemas"]["OwnEntries"];
export type OwnSection = components["schemas"]["OwnSection"];
export type OwnField = components["schemas"]["OwnField"];
export type OwnOutcome = components["schemas"]["OwnOutcome"];
export const OWN_KEY = ["health", "own"] as const;

export function ownQuery() {
  return queryOptions({ queryKey: OWN_KEY, queryFn: () => unwrap(api.GET("/api/v1/health/own")) });
}

/** Values of one area; the numbers go as typed, the server reads and checks them. */
export function saveOwn(body: components["schemas"]["OwnIn"]) {
  return unwrap(api.POST("/api/v1/health/own", { body }));
}

export function deleteOwn(id: number) {
  return unwrap(api.DELETE("/api/v1/health/own/{pk}", { params: { path: { pk: id } } }));
}
