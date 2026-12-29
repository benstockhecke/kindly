// The report for an appointment and the emergency card (the contract: /api/v1/visit; server: src/visit/api.py,
// logic: src/visit/views.py: report_data, save_questions, card_data, save_card).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Report = components["schemas"]["VisitReport"];
export type CardData = components["schemas"]["EmergencyCardOut"];
export type CardIn = components["schemas"]["EmergencyCardIn"];
export const REPORT_KEY = ["visit", "report"] as const;
export const CARD_KEY = ["visit", "emergency"] as const;

/** The report in one of its versions (``kind``: "" is the general one) over so many days. */
export function reportQuery(kind: string, days: string) {
  return queryOptions({
    queryKey: [...REPORT_KEY, kind, days],
    queryFn: () => unwrap(api.GET("/api/v1/visit/report", { params: { query: { kind, days } } })),
    placeholderData: keepPreviousData, // the report stays while another version loads
  });
}

export function saveQuestions(questions: string) {
  return unwrap(api.PUT("/api/v1/visit/report/questions", { body: { questions } }));
}

export function takeQuestion(key: string) {
  return unwrap(api.POST("/api/v1/visit/report/questions/{key}", { params: { path: { key } } }));
}

export function cardQuery() {
  return queryOptions({ queryKey: CARD_KEY, queryFn: () => unwrap(api.GET("/api/v1/visit/emergency")) });
}

export function saveCard(body: CardIn) {
  return unwrap(api.PUT("/api/v1/visit/emergency", { body }));
}
