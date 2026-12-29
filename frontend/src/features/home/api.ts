// The start page's data (the contract: GET /api/v1/home/start, server: src/home/api.py).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Start = components["schemas"]["Start"];
export type Widget = components["schemas"]["Widget"];
export type ValueBody = components["schemas"]["ValueBody"];
export type Body = Widget["body"];
export type BodyOf<K extends Body["kind"]> = Extract<Body, { kind: K }>;
export type Notice = components["schemas"]["Notice"];

export function startQuery() {
  return queryOptions({
    queryKey: ["home", "start"],
    // the client widens the contract's pairs ([day, value], [low, high]) to lists; the contract's type is the true one
    queryFn: (): Promise<Start> => unwrap(api.GET("/api/v1/home/start")) as Promise<Start>,
    staleTime: 60 * 1000,
  });
}

export const START_KEY = ["home", "start"] as const;

/** An open reminder of today is done (POST /api/v1/reminders/done). */
export function markDone(occurrence: { uid: string; day: string; time: string }) {
  return unwrap(api.POST("/api/v1/reminders/done", { body: { ...occurrence, state: "done" } }));
}

/** One planned intake of today answered from the start page (POST /api/v1/meds/{uid}/{action}, request, 2026-12-15. */
export function answerIntake(uid: string, action: "taken" | "skipped" | "open", slot: string, day: string) {
  return unwrap(
    api.POST("/api/v1/meds/{uid}/{action}", {
      params: { path: { uid, action } },
      body: { slot, day } as components["schemas"]["MedActionIn"], // the other fields have defaults on the server
    }),
  );
}

export type SorenessDay = components["schemas"]["SorenessDay"];

/** An entry of the moment: only the sliders the person moved (POST /api/v1/mind/moment). */
export function saveMoment({ ratings, note = "" }: { ratings: Record<string, number>; note?: string }) {
  return unwrap(api.POST("/api/v1/mind/moment", { body: { ratings, note } as components["schemas"]["Moment"] }));
}

/** A value entered on the start page (POST /api/v1/home/entry). */
export function saveEntry(body: components["schemas"]["EntryIn"]) {
  return unwrap(api.POST("/api/v1/home/entry", { body }));
}

export function sorenessQuery(day: string) {
  return queryOptions({
    queryKey: ["health", "soreness", day],
    queryFn: (): Promise<SorenessDay> =>
      unwrap(api.GET("/api/v1/health/soreness/{day}", { params: { path: { day } } })),
  });
}

export function saveSoreness(day: string, levels: Record<string, number>) {
  return unwrap(api.POST("/api/v1/health/soreness", { body: { day, levels } }));
}

export type Place = components["schemas"]["Place"];
export type KindOfWidget = components["schemas"]["KindOfWidget"];

/** Places and sizes of all widgets; one left out is removed. The answer is the layout as stored. */
export function saveLayout(widgets: Place[]) {
  return unwrap(api.PUT("/api/v1/home/layout", { body: { widgets } }));
}

/** The order of the widgets on a phone, apart from the places on a big screen (request, 2026-12-18. */
export function savePhoneOrder(ids: string[]) {
  return unwrap(api.PUT("/api/v1/home/phone-order", { body: { ids } }));
}

export function addWidget(type: string) {
  return unwrap(api.POST("/api/v1/home/widgets", { body: { type } }));
}

export type Options = components["schemas"]["Options"];
export type Choice = components["schemas"]["Choice"];

/** The settings of one widget: only the keys of its kind count, the server checks every value. */
export function saveSettings(id: string, settings: Record<string, unknown>) {
  return unwrap(api.PUT("/api/v1/home/widgets/{wid}/settings", { params: { path: { wid: id } }, body: { settings } }));
}

// Acute complaints as a quick entry (IllnessQuickEntry): the page of acute complaints, read and written through its
// own contract (/api/v1/illness, server: src/illness/api.py); a feature calls no other feature's code.
export const ILLNESS_KEY = ["illness"] as const;

export function illnessToday() {
  return queryOptions({
    queryKey: [...ILLNESS_KEY, ""],
    queryFn: () => unwrap(api.GET("/api/v1/illness", { params: { query: { d: "" } } })),
  });
}

export function saveSymptoms(body: components["schemas"]["IllnessSymptomsIn"]) {
  return unwrap(api.POST("/api/v1/illness/day", { body }));
}

export function saveTemperature(body: components["schemas"]["IllnessTemperatureIn"]) {
  return unwrap(api.POST("/api/v1/illness/temperature", { body }));
}

export type Chat = components["schemas"]["Chat"];
export type ChatMessage = components["schemas"]["ChatMessage"];
export const CHAT_KEY = ["assistant", "chat"] as const;

/** The chat with the assistant (ADR-0176, GET /api/v1/assistant/chat); asked again while an answer is written. */
export function chatQuery() {
  return queryOptions({
    queryKey: CHAT_KEY,
    queryFn: (): Promise<Chat> => unwrap(api.GET("/api/v1/assistant/chat")),
    refetchInterval: (query) =>
      query.state.data?.messages.some((m) => m.status === "pending" || m.status === "running") ? 1500 : false,
  });
}

/** A message, or the answer to a question of the assistant (``reply_to``: its message). */
export function sendChat(text: string, replyTo = "") {
  return unwrap(api.POST("/api/v1/assistant/chat", { body: { text, reply_to: replyTo } }));
}

/** Stops the answer being written (request, 2026-12-17. */
export function stopChat() {
  return unwrap(api.POST("/api/v1/assistant/chat/stop"));
}
