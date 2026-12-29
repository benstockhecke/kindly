// Women's health (the contract: /api/v1/women; server: src/women/api.py, logic: src/women/views.py: page_data,
// save_settings, save_day, suggest_strength, into_calendar).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Women = components["schemas"]["WomenPage"];
export type DayIn = components["schemas"]["WomenDayIn"];
export type SettingsIn = components["schemas"]["WomenSettingsIn"];
export type Calendar = components["schemas"]["WomenCalendar"];
export type Insight = components["schemas"]["MenopauseInsight"];
export type Body = components["schemas"]["MenopauseBody"];
export type Which = "cycle" | "menopause";
export interface Search {
  d?: string;
  m?: string;
  tab?: "insight" | "body";
}
export const WOMEN_KEY = ["women"] as const;

export function womenQuery(page: Which, search: Search) {
  return queryOptions({
    queryKey: [...WOMEN_KEY, page, search.d ?? "", search.m ?? "", search.tab ?? ""],
    queryFn: () =>
      unwrap(
        api.GET("/api/v1/women", {
          params: { query: { page, d: search.d ?? "", m: search.m ?? "", tab: search.tab ?? "" } },
        }),
      ),
    placeholderData: keepPreviousData,
  });
}

export function saveSettings(body: SettingsIn) {
  return unwrap(api.PUT("/api/v1/women/settings", { body }));
}

export function saveDay(body: DayIn) {
  return unwrap(api.PUT("/api/v1/women/day", { body }));
}

export function suggestStrength() {
  return unwrap(api.POST("/api/v1/women/strength"));
}

export function intoCalendar(day: string, label: string) {
  return unwrap(api.POST("/api/v1/women/calendar", { body: { day, label } }));
}

/** The monthly reminder of a questionnaire (MRS, PHQ-9): the questionnaires' own endpoint. */
export function remindMonthly(key: string, on: boolean) {
  return unwrap(
    api.PUT("/api/v1/questionnaires/{key}/reminder", { params: { path: { key } }, body: { every: on ? 30 : null } }),
  );
}
