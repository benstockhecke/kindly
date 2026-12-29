// The address of the reminders: /reminders/ (reminders/views.py: index hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { RemindersPage } from "./RemindersPage";

export function remindersRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/reminders/", component: RemindersPage });
}
