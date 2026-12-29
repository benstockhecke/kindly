// The address of "Modules and packages": /settings/modules/ ("?tab=modules" the single modules, "?package=<key>"
// a package to show, "?missing=<module>" a module another page needs, "?concern=…&age=…" the guided start).
// modules/views.py hands it to the app's shell.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import type { Asked } from "./api";
import { ModulesPage } from "./ModulesPage";

type Search = { tab?: string; package?: string; missing?: string; age?: string; concern?: string[] };

/** The page's address as it reads it. */
export function readModules(search: Record<string, unknown>): Search {
  const text = (value: unknown) => (typeof value === "string" ? value : "");
  const list = Array.isArray(search.concern) ? search.concern : search.concern === undefined ? null : [search.concern];
  const [tab, chosen, missing] = [text(search.tab), text(search.package), text(search.missing)];
  return {
    ...(tab === "modules" ? { tab } : {}),
    ...(chosen ? { package: chosen } : {}),
    ...(missing ? { missing } : {}),
    ...(search.age !== undefined ? { age: text(search.age) } : {}),
    ...(list ? { concern: list.filter((item): item is string => typeof item === "string") } : {}),
  };
}

export function modulesRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/settings/modules/",
    validateSearch: readModules,
    component: function ModulesRoute() {
      const search = route.useSearch();
      const asked: Asked = {
        tab: search.tab ?? "",
        package: search.package ?? "",
        missing: search.missing ?? "",
        age: search.age ?? "",
        concern: search.concern ?? [],
        answered: search.age !== undefined || search.concern !== undefined,
      };
      return <ModulesPage asked={asked} />;
    },
  });
  return route;
}
