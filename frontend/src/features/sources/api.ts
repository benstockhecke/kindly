// The data sources (the contract: /api/v1/sources; server: src/sources/api.py, logic: src/sources/views.py).
// Connecting, disconnecting and deleting need a fresh sign-in: a stale one is answered with 401 and the page is
// loaded again (api/client.ts), where the server asks for the password.
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";
import type { FormValues } from "../../ui/ServerForm";

export type Sources = components["schemas"]["SourcesPage"];
export type SourceCard = components["schemas"]["SourceCard"];
export type Source = components["schemas"]["SourcePage"];
export type Question = components["schemas"]["AskPage"];
export type Said = components["schemas"]["Said"];

export const SOURCES_KEY = ["sources"] as const;
const CHECK_EVERY = 5000; // a source being checked or fetched: look again, the worker is at it

export function sourcesQuery() {
  return queryOptions({ queryKey: [...SOURCES_KEY, "overview"], queryFn: () => unwrap(api.GET("/api/v1/sources")) });
}

export function sourceQuery(source: string) {
  return queryOptions({
    queryKey: [...SOURCES_KEY, "source", source],
    queryFn: () => unwrap(api.GET("/api/v1/sources/{source}", { params: { path: { source } } })),
    refetchInterval: (query) => (query.state.data?.status === "pending" ? CHECK_EVERY : false),
  });
}

export function syncNow(source: string) {
  return unwrap(api.POST("/api/v1/sources/{source}/sync", { params: { path: { source } } }));
}

/** A source of files on or off for "+ Enter" (request, 2026-12-13; off keeps its data. */
export function switchSource(source: string, on: boolean) {
  return unwrap(api.PUT("/api/v1/sources/{source}/switch", { params: { path: { source } }, body: { on } }));
}

export type WriteSetting = components["schemas"]["WriteSetting"];

/** How kindly writes into the service (ADR-0170): list or calendar, priority, label, reminder, time of day. */
export function saveWriteSettings(source: string, values: Record<string, string | boolean | string[]>) {
  return unwrap(api.PUT("/api/v1/sources/{source}/write-settings", { params: { path: { source } }, body: { values } }));
}

export function saveDataTypes(source: string, on: string[]) {
  return unwrap(api.PUT("/api/v1/sources/{source}/data-types", { params: { path: { source } }, body: { on } }));
}

/** What is asked: "connect", "disconnect", "delete-data", "delete-type" (item: the data type), "device-add",
 * "device-remove" (item: the device). */
export interface Ask {
  source: string;
  what: string;
  item: string;
}
const where = ({ source, what, item }: Ask) => ({ path: { source, what }, query: item ? { item } : {} });

export function askQuery(asked: Ask) {
  return queryOptions({
    queryKey: [...SOURCES_KEY, "ask", asked.source, asked.what, asked.item],
    queryFn: () => unwrap(api.GET("/api/v1/sources/{source}/ask/{what}", { params: where(asked) })),
    gcTime: 0, // asked anew each time: the form shows what is true now
    retry: false,
  });
}

export function answer(asked: Ask, values: FormValues) {
  return unwrap(api.POST("/api/v1/sources/{source}/ask/{what}", { params: where(asked), body: { values } }));
}

// What the server said after something was connected, removed or deleted: shown once on the page the app goes to.
let waiting: Said[] = [];
export function tellNext(said: Said[]): void {
  waiting = said;
}
export function takeSaid(): Said[] {
  const said = waiting;
  waiting = [];
  return said;
}
