// The headache diary (the contract: /api/v1/headache; server: src/headache/api.py, logic: src/headache/views.py:
// diary, act).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Diary = components["schemas"]["HeadacheDiary"];
export type AttackIn = components["schemas"]["AttackIn"];
export const HEADACHE_KEY = ["headache"] as const;

export function diaryQuery(d: string) {
  return queryOptions({
    queryKey: [...HEADACHE_KEY, d],
    queryFn: () => unwrap(api.GET("/api/v1/headache", { params: { query: { d } } })),
    placeholderData: keepPreviousData,
  });
}

export function addAttack(body: AttackIn) {
  return unwrap(api.POST("/api/v1/headache", { body }));
}

export function markFree(day: string, free: boolean) {
  return unwrap(api.POST("/api/v1/headache/free", { body: { day, free } }));
}

export function removeAttack(day: string, index: number) {
  return unwrap(api.DELETE("/api/v1/headache/{day}/{index}", { params: { path: { day, index } } }));
}
