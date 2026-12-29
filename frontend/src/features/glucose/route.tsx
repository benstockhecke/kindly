// The address of the glucose course: /glucose/ (glucose/views.py hands it to the app's shell; 404 without the
// module).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { GlucosePage } from "./GlucosePage";

export const glucoseRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/glucose/", component: GlucosePage });
