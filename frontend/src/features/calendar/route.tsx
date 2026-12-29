// The address of the calendar: /calendar/ with "?view=day|week|list", "?w=<weeks from now>", "?d=<day>"
// (planner/views.py: week hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { CalendarPage, type CalendarSearch } from "./CalendarPage";

const DAY = /^\d{4}-\d{2}-\d{2}$/;

export function readSearch(search: Record<string, unknown>): CalendarSearch {
  const found: CalendarSearch = {};
  if (search.view === "day" || search.view === "week" || search.view === "list") found.view = search.view;
  const weeks = Number(search.w);
  if (search.w !== undefined && Number.isInteger(weeks) && weeks !== 0) found.w = Math.max(-52, Math.min(52, weeks));
  if (typeof search.d === "string" && DAY.test(search.d)) found.d = search.d;
  return found;
}

export function calendarRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/calendar/",
    validateSearch: readSearch,
    component: function CalendarRoute() {
      return <CalendarPage search={route.useSearch()} />;
    },
  });
  return route;
}
