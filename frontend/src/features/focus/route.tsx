// The address of "Today at a glance": /focus/ (focus/views.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { FocusPage } from "./FocusPage";

export const focusRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/focus/", component: FocusPage });
