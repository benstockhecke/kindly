// The night's data (the contract: GET /api/v1/health/nights/{day}, health/api.py).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Night = components["schemas"]["Night"];
export type NightSeries = components["schemas"]["NightSeries"];
export type NightEvent = components["schemas"]["NightEvent"];
export type Source = NightSeries["source"];

/** A night changes only with a new upload: five minutes without asking again make paging feel instant. */
export function nightQuery(day: string) {
  return queryOptions({
    queryKey: ["health", "night", day],
    // the client widens the contract's [seconds, value] pairs to lists; the contract's type is the true one
    queryFn: (): Promise<Night> =>
      unwrap(api.GET("/api/v1/health/nights/{day}", { params: { path: { day } } })) as Promise<Night>,
    staleTime: 5 * 60 * 1000,
  });
}

export type NightList = components["schemas"]["NightList"];
export type NightRow = components["schemas"]["NightRow"];
export type NightPart = components["schemas"]["NightPart"];

export const NIGHTS_KEY = ["health", "nights"] as const;

/** The list of nights (GET /api/v1/health/nights); ``limit``: how many the page shows. */
export function nightsQuery(limit: number) {
  return queryOptions({
    queryKey: [...NIGHTS_KEY, limit],
    queryFn: (): Promise<NightList> => unwrap(api.GET("/api/v1/health/nights", { params: { query: { limit } } })),
    staleTime: 60 * 1000,
  });
}

/** Two entries count as one night from now on. */
export function joinNights(groups: number[][]) {
  return unwrap(api.POST("/api/v1/health/nights/join", { body: { groups } }));
}

/** One recording is taken out of its night. */
export function separateRecording(record: number, members: number[]) {
  return unwrap(api.POST("/api/v1/health/nights/separate", { body: { record, members } }));
}
