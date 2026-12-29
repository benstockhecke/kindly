// The address of the month calendar: /values/month/ (health/urls.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { MonthPage } from "./MonthPage";

export function monthRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/month/", component: MonthPage });
}
