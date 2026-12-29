// How kindly reads the person's data: laboratory values entered by hand, which source counts first, and what
// links recordings of the same time (the contract: /api/v1/health/lab, /health/source-order, /health/linking;
// server: src/health/api.py).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type LabList = components["schemas"]["LabList"];
export type SourceArea = components["schemas"]["SourceArea"];
export type LinkingSection = components["schemas"]["LinkingSection"];
export const LAB_KEY = ["health", "lab"] as const;
export const ORDER_KEY = ["health", "source-order"] as const;
export const LINKING_KEY = ["health", "linking"] as const;

export function labQuery() {
  return queryOptions({ queryKey: LAB_KEY, queryFn: () => unwrap(api.GET("/api/v1/health/lab")) });
}

export function deleteLab(id: number) {
  return unwrap(api.DELETE("/api/v1/health/lab/{pk}", { params: { path: { pk: id } } }));
}

export function orderQuery() {
  return queryOptions({ queryKey: ORDER_KEY, queryFn: () => unwrap(api.GET("/api/v1/health/source-order")) });
}

export function moveSource(body: components["schemas"]["MoveSource"]) {
  return unwrap(api.POST("/api/v1/health/source-order", { body }));
}

export function linkingQuery() {
  return queryOptions({ queryKey: LINKING_KEY, queryFn: () => unwrap(api.GET("/api/v1/health/linking")) });
}

export function chooseLinking(kind: string, method: string, params: Record<string, number>) {
  return unwrap(api.PUT("/api/v1/health/linking/{kind}", { params: { path: { kind } }, body: { method, params } }));
}

export type LabChoices = components["schemas"]["LabChoices"];
export type LabForm = components["schemas"]["LabForm"];
export type LabValues = components["schemas"]["LabValues"];
export type FormOutcome = components["schemas"]["FormOutcome"];

export function labChoicesQuery() {
  return queryOptions({
    queryKey: ["health", "lab-choices"],
    queryFn: () => unwrap(api.GET("/api/v1/health/lab-choices")),
    staleTime: 60 * 60 * 1000, // the catalogue changes with a release
  });
}

/** The form of a new value (by the value's code) or of one of the person's own (by its id). */
export function labFormQuery(target: { concept: string } | { record: number }) {
  return queryOptions({
    queryKey: ["health", "lab-form", target],
    queryFn: () => unwrap(api.GET("/api/v1/health/lab-form", { params: { query: target } })),
    gcTime: 0, // a form always starts from what the server has
  });
}

export function saveLab(target: { concept: string } | { record: number }, body: LabValues) {
  return "record" in target
    ? unwrap(api.PUT("/api/v1/health/lab/{pk}", { params: { path: { pk: target.record } }, body }))
    : unwrap(api.POST("/api/v1/health/lab", { params: { query: { concept: target.concept } }, body }));
}

// What the server said after saving, for the list the person comes back to (shown there once).
let told: FormOutcome | undefined;
export function tell(outcome: FormOutcome): void {
  told = outcome;
}
export function takeTold(): FormOutcome | undefined {
  const found = told;
  told = undefined;
  return found;
}
