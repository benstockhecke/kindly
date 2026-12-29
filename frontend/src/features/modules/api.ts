// "Modules and packages" (the contract: /api/v1/modules; server: src/modules/api.py, logic: src/modules/views.py:
// page_data, act).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Modules = components["schemas"]["ModulesPage"];
export type Package = components["schemas"]["PackageCard"];
export type Chip = components["schemas"]["ModuleChip"];

/** What stands in the page's address. */
export interface Asked {
  tab: string;
  package: string;
  missing: string;
  age: string;
  concern: string[];
  answered: boolean; // the guided start was sent (also with nothing ticked)
}

export function modulesQuery(asked: Asked) {
  const query = {
    ...(asked.tab ? { tab: asked.tab } : {}),
    ...(asked.package ? { package: asked.package } : {}),
    ...(asked.missing ? { missing: asked.missing } : {}),
    ...(asked.answered ? { age: asked.age } : {}),
    ...(asked.concern.length ? { concern: asked.concern } : {}),
  };
  return queryOptions({
    queryKey: ["modules", query],
    queryFn: () => unwrap(api.GET("/api/v1/modules", { params: { query } })),
  });
}

/** One of the page's actions. The server says where the page is loaded again: menu and tabs follow the modules. */
export async function act(values: Record<string, string | string[] | boolean>): Promise<void> {
  const answer = await unwrap(api.POST("/api/v1/modules", { body: { values } }));
  window.location.assign(answer.next);
}
