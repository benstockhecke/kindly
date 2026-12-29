// The page "People" (the contract: GET /api/v1/home/people, notes: /api/v1/sharing/notes; server: src/home/api.py,
// src/sharing/api.py).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type People = components["schemas"]["People"];
export const PEOPLE_KEY = ["home", "people"] as const;

export function peopleQuery() {
  return queryOptions({ queryKey: PEOPLE_KEY, queryFn: () => unwrap(api.GET("/api/v1/home/people")) });
}

/** A note for the next session: the chosen person sees it with the shared data. */
export function leaveNote(share: number, text: string) {
  return unwrap(api.POST("/api/v1/sharing/notes", { body: { share, text } }));
}

export function deleteNote(id: number) {
  return unwrap(api.DELETE("/api/v1/sharing/notes/{pk}", { params: { path: { pk: id } } }));
}
