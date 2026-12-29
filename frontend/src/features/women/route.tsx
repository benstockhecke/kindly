// The addresses of women's health: /women/ (cycle and pregnancy) and /women/menopause/ ("?tab=insight|body"),
// both with "?d=<day>" for the day's entry and "?m=2026-11" for the calendar; women/views.py hands them to the
// app's shell (404 or elsewhere when the page is not the person's).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import type { Search, Which } from "./api";
import { WomenPage } from "./WomenPage";

export function readSearch(search: Record<string, unknown>): Search {
  const found: Search = {};
  if (typeof search.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(search.d)) found.d = search.d;
  if (typeof search.m === "string" && /^\d{4}-\d{2}$/.test(search.m)) found.m = search.m;
  if (search.tab === "insight" || search.tab === "body") found.tab = search.tab;
  return found;
}

function page(parent: AnyRoute, path: "/women/" | "/women/menopause/", which: Which) {
  const route = createRoute({
    getParentRoute: () => parent,
    path,
    validateSearch: readSearch,
    component: function WomenRoute() {
      return <WomenPage which={which} search={route.useSearch()} />;
    },
  });
  return route;
}

export const womenRoute = (parent: AnyRoute) => page(parent, "/women/", "cycle");
export const menopauseRoute = (parent: AnyRoute) => page(parent, "/women/menopause/", "menopause");
