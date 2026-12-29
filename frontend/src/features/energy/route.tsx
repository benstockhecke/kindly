// The address of "Energy and strain": /energy/ (energy/views.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { EnergyPage } from "./EnergyPage";

export const energyRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/energy/", component: EnergyPage });
