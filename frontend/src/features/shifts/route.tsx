// The address of the shift plan: /shifts/ (shifts/views.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { ShiftsPage } from "./ShiftsPage";

export const shiftsRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/shifts/", component: ShiftsPage });
