// Medications and supplements (the contract: /api/v1/meds; server: src/meds/api.py, logic: src/meds/views.py:
// page, editing, save_med, put_photo, act).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type MedsData = components["schemas"]["MedsPage"];
export type Card = components["schemas"]["MedCard"];
export type Editing = components["schemas"]["MedEditing"];
export type MedIn = components["schemas"]["MedIn"];
export type MedActionIn = components["schemas"]["MedActionIn"];
export type Kind = "medication" | "supplement";
export type MedAction =
  | "taken"
  | "skipped"
  | "open"
  | "needed"
  | "remove_needed"
  | "effect"
  | "stop"
  | "resume"
  | "delete"
  | "take_line"
  | "lookup"
  | "take_lookup";
export const MEDS_KEY = ["meds"] as const;
const POLLS = 20; // while kindly reads a package or looks a product up: every three seconds, a minute at most

/** ``day``: a past day whose plan is shown (request, 2026-12-14; "" for today. */
export function medsQuery(only: Kind, day = "") {
  return queryOptions({
    queryKey: [...MEDS_KEY, "list", only, day],
    queryFn: () => unwrap(api.GET("/api/v1/meds", { params: { query: { only, ...(day ? { day } : {}) } } })),
  });
}

/** One medication for the form; asked again while the worker is still reading or looking up (ADR-0065). */
export function medQuery(uid: string) {
  return queryOptions({
    queryKey: [...MEDS_KEY, "one", uid],
    queryFn: () => unwrap(api.GET("/api/v1/meds/{uid}", { params: { path: { uid } } })),
    refetchInterval: (query) => {
      const med = query.state.data;
      const waiting = med?.reading === "pending" || med?.lookup?.status === "pending";
      return waiting && query.state.dataUpdateCount < POLLS ? 3000 : false;
    },
  });
}

export function saveMed(uid: string | null, body: MedIn) {
  return uid
    ? unwrap(api.PUT("/api/v1/meds/{uid}", { params: { path: { uid } }, body }))
    : unwrap(api.POST("/api/v1/meds", { body }));
}

/** The photo of the package goes as a file of a form, not as JSON. */
export function sendPhoto(uid: string, file: File) {
  return unwrap(
    api.POST("/api/v1/meds/{uid}/photo", {
      params: { path: { uid } },
      body: { photo: "" },
      bodySerializer: () => {
        const form = new FormData();
        form.append("photo", file);
        return form;
      },
    }),
  );
}

export function dropPhoto(uid: string) {
  return unwrap(api.DELETE("/api/v1/meds/{uid}/photo", { params: { path: { uid } } }));
}

export function actOnMed(uid: string, action: MedAction, body: Partial<MedActionIn> = {}) {
  return unwrap(
    api.POST("/api/v1/meds/{uid}/{action}", { params: { path: { uid, action } }, body: body as MedActionIn }),
  );
}

export type Act = (uid: string, action: MedAction, body?: Partial<MedActionIn>, saved?: () => void) => void;

export type Product = components["schemas"]["Product"];

/** What the camera read on the package (ADR-0174): the server finds the PZN in it and looks the product up. */
export function lookUpBarcode(code: string) {
  return unwrap(api.POST("/api/v1/meds/barcode", { body: { code } }));
}

/** A photo of the package's front: kindly reads it on its server and looks the product up (ADR-0174). */
export function lookUpPackage(file: File) {
  return unwrap(
    api.POST("/api/v1/meds/package", {
      body: { photo: "" },
      bodySerializer: () => {
        const form = new FormData();
        form.append("photo", file);
        return form;
      },
    }),
  );
}

export function productResult(uid: string) {
  return unwrap(api.GET("/api/v1/meds/product/{uid}", { params: { path: { uid } } }));
}
