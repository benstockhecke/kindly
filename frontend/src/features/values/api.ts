// "My values": every value with its main number, rating and a year of daily values (the contract:
// GET /api/v1/health/values, server: src/health/api.py, data: src/health/views.py: overview).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Values = components["schemas"]["Values"];
export type ValueTile = components["schemas"]["ValueTile"];
export type TileChart = components["schemas"]["TileChart"];

export function valuesQuery() {
  return queryOptions({
    queryKey: ["health", "values"],
    // the client widens the contract's [day, value] pairs to lists; the contract's type is the true one
    queryFn: (): Promise<Values> => unwrap(api.GET("/api/v1/health/values")) as Promise<Values>,
    staleTime: 60 * 1000,
  });
}

export type ValueHistory = components["schemas"]["ValueHistory"];

/** One value: its days, a summary and the data of its large chart (GET /api/v1/health/values/{code}). */
export function valueQuery(code: string) {
  return queryOptions({
    queryKey: ["health", "value", code],
    queryFn: () => unwrap(api.GET("/api/v1/health/values/{code}", { params: { path: { code } } })),
    staleTime: 60 * 1000,
  });
}
