// The address of "People": /people/ (home/hubs.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { PeoplePage } from "./PeoplePage";

export function peopleRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/people/", component: PeoplePage });
}
