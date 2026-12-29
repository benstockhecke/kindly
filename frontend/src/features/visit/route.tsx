// The addresses of the report for an appointment (/folder/report/ with "?for=<version>" and "?days=") and of the
// emergency card (/folder/emergency/); visit/views.py hands both to the app's shell.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { CardPage } from "./CardPage";
import { ReportPage, type ReportSearch } from "./ReportPage";

export function readSearch(search: Record<string, unknown>): ReportSearch {
  const found: ReportSearch = {};
  if (typeof search.for === "string" && /^[a-z_]{1,30}$/.test(search.for)) found.for = search.for;
  const days = Number(search.days);
  if (search.days !== undefined && Number.isInteger(days) && days > 0 && days <= 366) found.days = days;
  return found;
}

export function reportRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/folder/report/",
    validateSearch: readSearch,
    component: function ReportRoute() {
      return <ReportPage search={route.useSearch()} />;
    },
  });
  return route;
}

export function emergencyRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/folder/emergency/", component: CardPage });
}
