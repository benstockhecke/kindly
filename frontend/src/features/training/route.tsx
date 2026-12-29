// The address of the trainings' page: /values/trainings/ (health/urls.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { TrainingsPage } from "./TrainingsPage";

export function trainingsRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/trainings/", component: TrainingsPage });
}
