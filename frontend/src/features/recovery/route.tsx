// The addresses of the recovery plan (/recovery/) and of the plan for risky moments (/recovery/plan/), one frame;
// recovery/views.py hands both to the app's shell (404 without the module).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { RecoveryPage, RecoveryPlanPage } from "./Pages";

export const recoveryRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/recovery/", component: RecoveryPage });
export const recoveryPlanRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/recovery/plan/", component: RecoveryPlanPage });
