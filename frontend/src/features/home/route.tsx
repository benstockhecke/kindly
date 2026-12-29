// The address of the start page: "/". Accounts that accompany others still get the server's page there.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { START_PATH, StartPage } from "./StartPage";

export function startRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: START_PATH, component: StartPage });
}
