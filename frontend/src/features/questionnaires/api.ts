// The questionnaires (the contract: /api/v1/questionnaires; server: src/questionnaires/api.py, logic:
// src/questionnaires/views.py: overview, form, answer, outcome_of, remind).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Questionnaires = components["schemas"]["Questionnaires"];
export type Questionnaire = components["schemas"]["Questionnaire"];
export type Result = components["schemas"]["Result"];
export const LIST_KEY = ["questionnaires"] as const;

export function listQuery() {
  return queryOptions({ queryKey: LIST_KEY, queryFn: () => unwrap(api.GET("/api/v1/questionnaires")) });
}

export function formQuery(key: string) {
  return queryOptions({
    queryKey: [...LIST_KEY, key, "form"],
    queryFn: () => unwrap(api.GET("/api/v1/questionnaires/{key}", { params: { path: { key } } })),
    staleTime: 60 * 60 * 1000, // the questions change with a release
  });
}

export function resultQuery(key: string) {
  return queryOptions({
    queryKey: [...LIST_KEY, key, "result"],
    queryFn: () => unwrap(api.GET("/api/v1/questionnaires/{key}/result", { params: { path: { key } } })),
  });
}

export function sendAnswers(key: string, answers: Record<string, string>) {
  return unwrap(api.POST("/api/v1/questionnaires/{key}", { params: { path: { key } }, body: { answers } }));
}

export function setReminder(key: string, every: number | null) {
  return unwrap(api.PUT("/api/v1/questionnaires/{key}/reminder", { params: { path: { key } }, body: { every } }));
}
