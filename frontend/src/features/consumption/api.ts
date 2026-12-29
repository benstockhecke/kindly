// The drinks diary and "Smoke-free" (the contract: /api/v1/consumption; server: src/consumption/api.py, logic:
// src/consumption/views.py: drinks, save_drinks, smoke_free, save_smoking).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Drinks = components["schemas"]["DrinksDiary"];
export type Smoke = components["schemas"]["SmokeFree"];
export const DRINKS_KEY = ["consumption", "alcohol"] as const;
export const SMOKE_KEY = ["consumption", "smokefree"] as const;

export function drinksQuery(d: string) {
  return queryOptions({
    queryKey: [...DRINKS_KEY, d],
    queryFn: () => unwrap(api.GET("/api/v1/consumption/alcohol", { params: { query: { d } } })),
    placeholderData: keepPreviousData,
  });
}

export function saveDrinks(day: string, glasses: Record<string, number>, none: boolean) {
  return unwrap(api.PUT("/api/v1/consumption/alcohol", { body: { day, glasses, none } }));
}

export function smokeQuery() {
  return queryOptions({ queryKey: SMOKE_KEY, queryFn: () => unwrap(api.GET("/api/v1/consumption/smokefree")) });
}

export function noteSmoking(craving: number | null, cigarettes: number | null) {
  return unwrap(api.POST("/api/v1/consumption/smokefree", { body: { craving, cigarettes } }));
}

export function saveStop(day: string) {
  return unwrap(api.PUT("/api/v1/consumption/smokefree/stop", { body: { day } }));
}
