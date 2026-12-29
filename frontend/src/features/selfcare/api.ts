// Self-care (the contract: /api/v1/selfcare; server: src/selfcare/api.py, logic: src/selfcare/views.py).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type CheckupsData = components["schemas"]["Checkups"];
export type Checkup = components["schemas"]["Checkup"];
export type PressureData = components["schemas"]["Pressure"];
export type PressureIn = components["schemas"]["PressureIn"];
export type MenData = components["schemas"]["MenDay"];
export type MenIn = components["schemas"]["MenIn"];
export type SleepData = components["schemas"]["SleepDiary"];
export type SleepIn = components["schemas"]["SleepIn"];
export type PresetLink = components["schemas"]["PresetLink"];
export const SELFCARE_KEY = ["selfcare"] as const;

export function checkupsQuery() {
  return queryOptions({
    queryKey: [...SELFCARE_KEY, "checkups"],
    queryFn: () => unwrap(api.GET("/api/v1/selfcare/checkups")),
  });
}

export function saveBirthYear(year: number) {
  return unwrap(api.PUT("/api/v1/selfcare/checkups/birth-year", { body: { year } }));
}

export function actOnCheckup(key: string, action: "done" | "calendar", day: string) {
  return unwrap(
    api.POST("/api/v1/selfcare/checkups/{key}/{action}", { params: { path: { key, action } }, body: { day } }),
  );
}

export function pressureQuery() {
  return queryOptions({
    queryKey: [...SELFCARE_KEY, "pressure"],
    queryFn: () => unwrap(api.GET("/api/v1/selfcare/pressure")),
  });
}

export function savePressure(body: PressureIn) {
  return unwrap(api.POST("/api/v1/selfcare/pressure", { body }));
}

export function menQuery(d: string) {
  return queryOptions({
    queryKey: [...SELFCARE_KEY, "men", d],
    queryFn: () => unwrap(api.GET("/api/v1/selfcare/men", { params: { query: { d } } })),
    placeholderData: keepPreviousData,
  });
}

export function saveMen(body: MenIn) {
  return unwrap(api.PUT("/api/v1/selfcare/men", { body }));
}

export function sleepQuery(d: string) {
  return queryOptions({
    queryKey: [...SELFCARE_KEY, "sleep", d],
    queryFn: () => unwrap(api.GET("/api/v1/selfcare/sleep", { params: { query: { d } } })),
    placeholderData: keepPreviousData,
  });
}

export function saveSleep(body: SleepIn) {
  return unwrap(api.PUT("/api/v1/selfcare/sleep", { body }));
}
