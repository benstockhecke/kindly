// Acute illness (the contract: /api/v1/illness; server: src/illness/api.py, logic: src/illness/views.py: page, act).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Illness = components["schemas"]["Illness"];
export type SymptomsIn = components["schemas"]["IllnessSymptomsIn"];
export type TemperatureIn = components["schemas"]["IllnessTemperatureIn"];
export type PhaseIn = components["schemas"]["IllnessPhaseIn"];
export const ILLNESS_KEY = ["illness"] as const;

export function illnessQuery(d: string, e = "") {
  return queryOptions({
    queryKey: [...ILLNESS_KEY, d, e],
    queryFn: () => unwrap(api.GET("/api/v1/illness", { params: { query: { d, e } } })),
    placeholderData: keepPreviousData,
  });
}

export function saveSymptoms(body: SymptomsIn) {
  return unwrap(api.POST("/api/v1/illness/day", { body }));
}

export function saveTemperature(body: TemperatureIn) {
  return unwrap(api.POST("/api/v1/illness/temperature", { body }));
}

export type PhaseChange = Pick<PhaseIn, "action"> & Partial<PhaseIn>;

export function changePhase(change: PhaseChange) {
  return unwrap(api.POST("/api/v1/illness/phase", { body: { day: "", start: "", ...change } }));
}

export type IllnessRecord = components["schemas"]["IllnessRecord"];

/** An entry deleted: symptoms, or a temperature entered by hand (request, 2026-12-13. */
export function removeEntry(record: IllnessRecord) {
  return unwrap(
    api.DELETE("/api/v1/illness/entry/{entry}", {
      params: { path: { entry: record.id }, query: { kind: record.kind } },
    }),
  );
}
