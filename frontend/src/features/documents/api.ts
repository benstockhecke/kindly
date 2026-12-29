// Documents (the contract: /api/v1/documents; server: src/documents/api.py, logic: src/documents/views.py:
// listing, upload, detail_data, change, take, read_again).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type DocsData = components["schemas"]["DocsPage"];
export type Doc = components["schemas"]["DocDetail"];
export type DocIn = components["schemas"]["DocIn"];
export type Found = components["schemas"]["FoundValue"];
export type TakeRow = components["schemas"]["TakeRow"];
export const DOCS_KEY = ["documents"] as const;
const POLLS = 20; // while the worker reads a report: every four seconds, a good minute at most

export function docsQuery(category: string) {
  return queryOptions({
    queryKey: [...DOCS_KEY, "list", category],
    queryFn: () => unwrap(api.GET("/api/v1/documents", { params: { query: { category } } })),
  });
}

/** One document; asked again while the worker is still reading its values (ADR-0044). */
export function docQuery(uid: string) {
  return queryOptions({
    queryKey: [...DOCS_KEY, "one", uid],
    queryFn: () => unwrap(api.GET("/api/v1/documents/{uid}", { params: { path: { uid } } })),
    refetchInterval: (query) =>
      query.state.data?.status === "pending" && query.state.dataUpdateCount < POLLS ? 4000 : false,
  });
}

/** The file goes as a form, with the fields beside it; never the file's name (it may name the person). */
export function uploadDoc(file: File, fields: DocIn) {
  return unwrap(
    api.POST("/api/v1/documents", {
      body: { ...fields, file: "" },
      bodySerializer: () => {
        const form = new FormData();
        form.append("file", file, "document");
        for (const [key, value] of Object.entries(fields)) form.append(key, value);
        return form;
      },
    }),
  );
}

export function changeDoc(uid: string, body: DocIn) {
  return unwrap(api.PUT("/api/v1/documents/{uid}", { params: { path: { uid } }, body }));
}

export function deleteDoc(uid: string) {
  return unwrap(api.DELETE("/api/v1/documents/{uid}", { params: { path: { uid } } }));
}

export function readAgain(uid: string) {
  return unwrap(api.POST("/api/v1/documents/{uid}/read", { params: { path: { uid } } }));
}

export function takeValues(uid: string, sampled_on: string, rows: TakeRow[]) {
  return unwrap(api.POST("/api/v1/documents/{uid}/take", { params: { path: { uid } }, body: { sampled_on, rows } }));
}
