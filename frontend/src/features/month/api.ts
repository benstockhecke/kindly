// A month as a calendar (the contract: GET /api/v1/health/month/{month}, PUT /api/v1/health/month-values;
// server: src/health/api.py, data: src/health/views.py: month_calendar).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Month = components["schemas"]["Month"];
export type MonthWeek = components["schemas"]["MonthWeek"];
export const MONTH_KEY = ["health", "month"] as const;

/** ``month``: "2026-11", or "" for this month. */
export function monthQuery(month: string) {
  return queryOptions({
    queryKey: [...MONTH_KEY, month],
    queryFn: () => unwrap(api.GET("/api/v1/health/month/{month}", { params: { path: { month: month || "now" } } })),
    staleTime: 60 * 1000,
  });
}

/** The values the calendar shows, kept in the account so they hold on every device. */
export function chooseValues(codes: string[]) {
  return unwrap(api.PUT("/api/v1/health/month-values", { body: { codes } }));
}
