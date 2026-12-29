// The calendar (the contract: /api/v1/calendar; server: src/planner/api.py, logic: src/planner/views.py:
// week_data, act).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Week = components["schemas"]["CalendarWeek"];
export type Day = components["schemas"]["CalendarDay"];
export type Item = components["schemas"]["CalendarItem"];
export type EntryIn = components["schemas"]["CalendarEntryIn"];
export type View = "list" | "week" | "day";
export type ItemAction = "accept" | "decline" | "done" | "skipped" | "delete";
export const CALENDAR_KEY = ["calendar"] as const;

/** The week ``w`` weeks from now, or the week of the day ``d``. */
export function weekQuery(w: number, d: string | undefined) {
  return queryOptions({
    queryKey: [...CALENDAR_KEY, w, d ?? ""],
    queryFn: () => unwrap(api.GET("/api/v1/calendar", { params: { query: d ? { d } : { w } } })),
    placeholderData: keepPreviousData, // the week stays while another one loads
  });
}

export function addEntry(body: EntryIn) {
  return unwrap(api.POST("/api/v1/calendar", { body }));
}

export function editEntry(uid: string, body: EntryIn) {
  return unwrap(api.PUT("/api/v1/calendar/{uid}", { params: { path: { uid } }, body }));
}

export function moveEntry(uid: string, from_day: string, day: string, start: string) {
  return unwrap(api.POST("/api/v1/calendar/{uid}/move", { params: { path: { uid } }, body: { from_day, day, start } }));
}

export function actOnEntry(uid: string, action: ItemAction) {
  return unwrap(api.POST("/api/v1/calendar/{uid}/{action}", { params: { path: { uid, action } } }));
}

export type LoadRules = components["schemas"]["LoadRulesOut"];
export const LOAD_RULES_KEY = ["calendar-load-rules"] as const;

/** Beginnings of titles whose appointments never count as load (request, 2026-12-20. */
export function loadRulesQuery() {
  return queryOptions({
    queryKey: LOAD_RULES_KEY,
    queryFn: () => unwrap(api.GET("/api/v1/calendar/load-rules")),
  });
}

export function changeLoadRules(add: string[], remove: string[]) {
  return unwrap(api.POST("/api/v1/calendar/load-rules", { body: { add, remove } }));
}

/** "2026-12-11" some days on. */
export function addDays(day: string, n: number): string {
  const at = new Date(`${day}T00:00:00Z`);
  at.setUTCDate(at.getUTCDate() + n);
  return at.toISOString().slice(0, 10);
}

/** Minutes of the day as "09:30". */
export function clock(minutes: number): string {
  return `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
}
