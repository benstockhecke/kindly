// "Today at a glance" (the contract: /api/v1/focus; server: src/focus/api.py, logic: src/focus/views.py: glance).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Glance = components["schemas"]["FocusGlance"];

export function glanceQuery() {
  return queryOptions({ queryKey: ["focus"], queryFn: () => unwrap(api.GET("/api/v1/focus")) });
}
