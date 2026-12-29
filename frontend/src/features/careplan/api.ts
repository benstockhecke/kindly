// The plan (the contract: /api/v1/careplan; server: src/careplan/api.py, logic: src/careplan/views.py: plan, act).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type CarePlan = components["schemas"]["CarePlan"];
export type PlanTask = components["schemas"]["PlanTask"];
export type PlanTaskIn = components["schemas"]["PlanTaskIn"];
export type PlanActionIn = components["schemas"]["PlanActionIn"];
export type PlanAction =
  | "accept"
  | "decline"
  | "tick"
  | "feedback"
  | "keep"
  | "adapt_on"
  | "adapt_off"
  | "link"
  | "unlink"
  | "hevy"
  | "end"
  | "delete";
export const PLAN_KEY = ["careplan"] as const;

export function planQuery() {
  return queryOptions({ queryKey: PLAN_KEY, queryFn: () => unwrap(api.GET("/api/v1/careplan")) });
}

export function addTask(body: Partial<PlanTaskIn> & Pick<PlanTaskIn, "kind">) {
  return unwrap(api.POST("/api/v1/careplan", { body: body as PlanTaskIn }));
}

export function actOnTask(uid: string, action: PlanAction, body: Partial<PlanActionIn> = {}) {
  return unwrap(
    api.POST("/api/v1/careplan/{uid}/{action}", { params: { path: { uid, action } }, body: body as PlanActionIn }),
  );
}

/** What a row can ask the page to do. */
export type Act = (uid: string, action: PlanAction, body?: Partial<PlanActionIn>) => void;
