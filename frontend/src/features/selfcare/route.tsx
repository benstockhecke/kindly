// The addresses of self-care: check-ups, blood pressure, men's health ("?d=<day>") and the sleep diary
// ("?d=<day>"); selfcare/views.py hands them to the app's shell, each in its own frame.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { CheckupsPage } from "./CheckupsPage";
import { MenPage } from "./MenPage";
import { PressurePage } from "./PressurePage";
import { SleepPage } from "./SleepPage";

const day = (search: Record<string, unknown>): { d?: string } =>
  typeof search.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(search.d) ? { d: search.d } : {};

export const checkupsRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/selfcare/checkups/", component: CheckupsPage });
export const pressureRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/selfcare/blood-pressure/", component: PressurePage });

export function menRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/selfcare/men/",
    validateSearch: day,
    component: function MenRoute() {
      return <MenPage d={route.useSearch().d ?? ""} />;
    },
  });
  return route;
}

export function sleepDiaryRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/selfcare/sleep-diary/",
    validateSearch: day,
    component: function SleepRoute() {
      return <SleepPage d={route.useSearch().d ?? ""} />;
    },
  });
  return route;
}
