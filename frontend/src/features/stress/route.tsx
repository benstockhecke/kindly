// The addresses of "My stress" (/mind/stress/), the short exercises (/mind/stress/exercises/) and one exercise
// (/mind/stress/exercises/<key>/); mind/stress_views.py hands them to the app's shell, all in one frame.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { ExercisePage, ExercisesPage, StressPage } from "./Pages";

export const stressRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/mind/stress/", component: StressPage });
export const exercisesRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/mind/stress/exercises/", component: ExercisesPage });

export function exerciseRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/mind/stress/exercises/$key/",
    component: function ExerciseRoute() {
      return <ExercisePage name={route.useParams().key} />;
    },
  });
  return route;
}
