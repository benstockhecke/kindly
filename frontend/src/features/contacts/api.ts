// The address book (the contract: /api/v1/contacts; server: src/contacts/api.py, logic: src/contacts/views.py:
// listing, directory, act).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type AddressBook = components["schemas"]["AddressBook"];
export type Contact = components["schemas"]["ContactEntry"];
export type ContactIn = components["schemas"]["ContactIn"];
export type DirectoryEntry = components["schemas"]["DirectoryEntry"];
export const CONTACTS_KEY = ["contacts"] as const;

export function contactsQuery() {
  return queryOptions({ queryKey: CONTACTS_KEY, queryFn: () => unwrap(api.GET("/api/v1/contacts")) });
}

/** Professionals with a kindly account, by name, practice or place. */
export function searchDirectory(q: string) {
  return unwrap(api.GET("/api/v1/contacts/directory", { params: { query: { q } } }));
}

export function addContact(body: Partial<ContactIn>) {
  return unwrap(api.POST("/api/v1/contacts", { body: body as ContactIn }));
}

export function editContact(id: number, body: Partial<ContactIn>) {
  return unwrap(api.PUT("/api/v1/contacts/{pk}", { params: { path: { pk: id } }, body: body as ContactIn }));
}

export function changeContact(id: number, action: "seen" | "unlink" | "delete") {
  return unwrap(api.POST("/api/v1/contacts/{pk}/{action}", { params: { path: { pk: id, action } } }));
}
