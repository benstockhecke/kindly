// The addresses of goals (/goals/, under "Plan") and self-experiments (/goals/experiments/, under "Insights";
// "?preset=<key>" fills the form with a ready-made one). goals/views.py hands both to the app's shell.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { GoalsPage } from "./GoalsPage";
import { TrialsPage } from "./TrialsPage";

export function goalsRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/goals/", component: GoalsPage });
}

export function trialsRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/goals/experiments/",
    validateSearch: (search: Record<string, unknown>): { preset?: string } =>
      typeof search.preset === "string" && search.preset ? { preset: search.preset } : {},
    component: function TrialsRoute() {
      return <TrialsPage preset={route.useSearch().preset ?? ""} />;
    },
  });
  return route;
}
