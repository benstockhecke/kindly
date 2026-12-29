// Sharing (the contract: /api/v1/sharing; server: src/sharing/api.py, logic: src/sharing/views.py). Everything
// that changes who sees what needs a fresh sign-in: a stale one is answered with 401 and the page is loaded again
// (api/client.ts), where the server asks for the password.
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";
import type { FormValues } from "../../ui/ServerForm";

export type Shares = components["schemas"]["SharesPage"];
export type Card = components["schemas"]["ShareCard"];
export type NewShare = components["schemas"]["NewShare"];
export type EditShare = components["schemas"]["EditShare"];
export type Scope = components["schemas"]["ScopeArea"];
export type Asked = components["schemas"]["FocusRequest"];
export type Said = components["schemas"]["Said"];

export const SHARING_KEY = ["sharing"] as const;

/** What stands in the address of a new share: the relation, whether the usual areas are ticked, a contact. */
export interface NewQuery {
  role: string;
  usual: boolean;
  contact: string;
}
const query = ({ role, usual, contact }: NewQuery) => ({
  role,
  ...(usual ? { usual: true } : {}),
  ...(contact ? { contact } : {}),
});

export function sharesQuery() {
  return queryOptions({ queryKey: [...SHARING_KEY, "overview"], queryFn: () => unwrap(api.GET("/api/v1/sharing")) });
}

export function relationsQuery() {
  return queryOptions({
    queryKey: [...SHARING_KEY, "relations"],
    queryFn: () => unwrap(api.GET("/api/v1/sharing/relations")),
    staleTime: 60 * 60 * 1000, // the same for everybody
  });
}

export function newShareQuery(asked: NewQuery) {
  return queryOptions({
    queryKey: [...SHARING_KEY, "new", asked.role, asked.usual, asked.contact],
    queryFn: () => unwrap(api.GET("/api/v1/sharing/new", { params: { query: query(asked) } })),
    gcTime: 0, // a form is asked for anew each time: it shows what is true now
  });
}

export function createShare(asked: NewQuery, values: FormValues) {
  return unwrap(api.POST("/api/v1/sharing/new", { params: { query: query(asked) }, body: { values } }));
}

/** The link and its code, handed out once. */
export function newLink() {
  return unwrap(api.GET("/api/v1/sharing/link"));
}

export function editQuery(pk: number) {
  return queryOptions({
    queryKey: [...SHARING_KEY, "edit", pk],
    queryFn: () => unwrap(api.GET("/api/v1/sharing/{pk}/edit", { params: { path: { pk } } })),
    gcTime: 0,
  });
}

export function changeShare(pk: number, values: FormValues) {
  return unwrap(api.PUT("/api/v1/sharing/{pk}", { params: { path: { pk } }, body: { values } }));
}

export function endShare(pk: number) {
  return unwrap(api.POST("/api/v1/sharing/{pk}/end", { params: { path: { pk } } }));
}

export function shareWithTeam(pk: number) {
  return unwrap(api.POST("/api/v1/sharing/{pk}/team", { params: { path: { pk } } }));
}

export function resetFocus(pk: number) {
  return unwrap(api.DELETE("/api/v1/sharing/{pk}/focus", { params: { path: { pk } } }));
}

export function requestQuery(pk: number) {
  return queryOptions({
    queryKey: [...SHARING_KEY, "request", pk],
    queryFn: () => unwrap(api.GET("/api/v1/sharing/{pk}/request", { params: { path: { pk } } })),
    gcTime: 0,
    retry: false,
  });
}

export function decide(pk: number, decision: { approve: boolean; keep: string[]; only: string[] }) {
  return unwrap(api.POST("/api/v1/sharing/{pk}/request", { params: { path: { pk } }, body: decision }));
}

// What the server said after a share was made, changed or decided: shown once on the overview the app goes to.
let waiting: Said[] = [];
export function tellNext(said: Said[]): void {
  waiting = said;
}
export function takeSaid(): Said[] {
  const said = waiting;
  waiting = [];
  return said;
}

export type Talks = components["schemas"]["Talks"];
export type Talk = components["schemas"]["TalkPage"];

const UNREAD_EVERY = 60_000; // an open list or conversation looks for new messages once a minute

export function talksQuery() {
  return queryOptions({
    queryKey: [...SHARING_KEY, "messages"],
    queryFn: () => unwrap(api.GET("/api/v1/sharing/messages")),
    refetchInterval: UNREAD_EVERY,
  });
}

export function talkQuery(pk: number) {
  return queryOptions({
    queryKey: [...SHARING_KEY, "messages", pk],
    queryFn: () => unwrap(api.GET("/api/v1/sharing/messages/{pk}", { params: { path: { pk } } })),
    refetchInterval: UNREAD_EVERY,
  });
}

export function sendMessage(pk: number, text: string) {
  return unwrap(api.POST("/api/v1/sharing/messages/{pk}", { params: { path: { pk } }, body: { text } }));
}

export function switchMessages(pk: number, off: boolean) {
  return unwrap(api.PUT("/api/v1/sharing/messages/{pk}/switch", { params: { path: { pk } }, body: { off } }));
}
