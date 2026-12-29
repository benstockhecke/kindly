// The diary (the contract: /api/v1/mind; server: src/mind/api.py, logic: src/mind/views.py: diary_data,
// save_moment, save_review, delete_entry, month_data, day_data, week_data).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Today = components["schemas"]["DiaryToday"];
export type Entry = components["schemas"]["DiaryEntry"];
export type WordGroup = components["schemas"]["DiaryWordGroup"];
export type MomentIn = components["schemas"]["Moment"];
export type ReviewIn = components["schemas"]["Review"];
export const DIARY_KEY = ["diary"] as const;

export function todayQuery() {
  return queryOptions({ queryKey: [...DIARY_KEY, "today"], queryFn: () => unwrap(api.GET("/api/v1/mind/diary")) });
}

export function monthQuery(m: string) {
  return queryOptions({
    queryKey: [...DIARY_KEY, "month", m],
    queryFn: () => unwrap(api.GET("/api/v1/mind/month", { params: { query: { m } } })),
    placeholderData: keepPreviousData,
  });
}

export function dayQuery(day: string) {
  return queryOptions({
    queryKey: [...DIARY_KEY, "day", day],
    queryFn: () => unwrap(api.GET("/api/v1/mind/day/{day}", { params: { path: { day } } })),
  });
}

export function weekQuery(w: number) {
  return queryOptions({
    queryKey: [...DIARY_KEY, "week", w],
    queryFn: () => unwrap(api.GET("/api/v1/mind/week", { params: { query: { w } } })),
    placeholderData: keepPreviousData,
  });
}

export function saveMoment(body: MomentIn) {
  return unwrap(api.POST("/api/v1/mind/moment", { body }));
}

export function saveReview(body: ReviewIn) {
  return unwrap(api.PUT("/api/v1/mind/review", { body }));
}

export function deleteEntry(key: string) {
  return unwrap(api.DELETE("/api/v1/mind/entries/{key}", { params: { path: { key } } }));
}

/** Only the sliders that were touched count. */
export function given(ratings: Record<string, number | null>): Record<string, number> {
  return Object.fromEntries(Object.entries(ratings).filter((entry): entry is [string, number] => entry[1] !== null));
}
