// The reminders (the contract: GET/POST /api/v1/reminders, POST /api/v1/reminders/{uid}/{action},
// POST /api/v1/reminders/done; server: src/reminders/api.py, logic: src/reminders/views.py: overview, act, settle).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Reminders = components["schemas"]["Reminders"];
export type Due = components["schemas"]["Due"];
export const REMINDERS_KEY = ["reminders"] as const;

export function remindersQuery() {
  return queryOptions({ queryKey: REMINDERS_KEY, queryFn: () => unwrap(api.GET("/api/v1/reminders")) });
}

export function addReminder(body: components["schemas"]["NewReminder"]) {
  return unwrap(api.POST("/api/v1/reminders", { body }));
}

/** Pause or resume, also by email or not, or delete one of the person's reminders. */
export function changeReminder(uid: string, action: "toggle" | "email" | "delete") {
  return unwrap(api.POST("/api/v1/reminders/{uid}/{action}", { params: { path: { uid, action } } }));
}

/** One occurrence of today is done, or put aside for today. */
export function settle(due: Due, state: "done" | "dismissed") {
  return unwrap(api.POST("/api/v1/reminders/done", { body: { uid: due.uid, day: due.day, time: due.time, state } }));
}
