// The addresses of the reading pages of "My data" (health/urls.py hands them to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { EntriesPage } from "./EntriesPage";
import { HabitsPage } from "./HabitsPage";
import { MealsPage } from "./MealsPage";

export function habitsRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/habits/", component: HabitsPage });
}

export function mealsRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/meals/", component: MealsPage });
}

export function entriesRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/entries/", component: EntriesPage });
}
