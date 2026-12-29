// The address of "Use offline": /settings/offline/ (offline/views.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { SetupPage } from "./SetupPage";

export function offlineRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/settings/offline/", component: SetupPage });
}
