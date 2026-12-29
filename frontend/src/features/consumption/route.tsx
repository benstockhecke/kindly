// The addresses of the drinks diary (/consumption/alcohol/, "?d=<day>") and of "Smoke-free"
// (/consumption/smokefree/); consumption/views.py hands both to the app's shell.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { DrinksPage } from "./DrinksPage";
import { SmokefreePage } from "./SmokefreePage";

export function drinksRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/consumption/alcohol/",
    validateSearch: (search: Record<string, unknown>): { d?: string } =>
      typeof search.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(search.d) ? { d: search.d } : {},
    component: function DrinksRoute() {
      return <DrinksPage d={route.useSearch().d ?? ""} />;
    },
  });
  return route;
}

export const smokefreeRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/consumption/smokefree/", component: SmokefreePage });
