// The hub pages (the contract: GET /api/v1/home/entry, /home/topics and /home/topics/{key}, server:
// src/home/api.py; a topic's page: src/home/hubs.py: theme_data).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Entry = components["schemas"]["EntryHub"];
export type Theme = components["schemas"]["ThemePage"];
export type GoodToday = components["schemas"]["GoodToday"];

export function entryQuery() {
  return queryOptions({
    queryKey: ["home", "entry"],
    queryFn: () => unwrap(api.GET("/api/v1/home/entry")),
    staleTime: 5 * 60 * 1000, // changes only when a module is switched on or off
  });
}

export function topicsQuery() {
  return queryOptions({
    queryKey: ["home", "topics"],
    queryFn: () => unwrap(api.GET("/api/v1/home/topics")),
    staleTime: 5 * 60 * 1000,
  });
}

export function themeQuery(key: string) {
  return queryOptions({
    queryKey: ["home", "topics", key],
    queryFn: () => unwrap(api.GET("/api/v1/home/topics/{key}", { params: { path: { key } } })),
  });
}

/** How are you right now: only the sliders that were touched (an entry of the diary). */
export function checkIn(ratings: Record<string, number>) {
  return unwrap(api.POST("/api/v1/mind/moment", { body: { ratings } as components["schemas"]["Moment"] }));
}

/** The answer to "How do you feel today?": the own answer comes before the numbers. */
export function sayFeel(feel: number) {
  return unwrap(api.POST("/api/v1/health/training-feel", { body: { feel } }));
}
