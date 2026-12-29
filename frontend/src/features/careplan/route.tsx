// The address of "My plan": /plan/ (careplan/views.py: index hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { PlanPage } from "./PlanPage";

export function carePlanRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/plan/", component: PlanPage });
}
