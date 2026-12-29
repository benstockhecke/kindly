// The address of the manual entries: /values/own/ (health/views.py: own hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { OwnPage } from "./OwnPage";

export function ownRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/own/", component: OwnPage });
}
