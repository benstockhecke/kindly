// The addresses of the questionnaires: the list, one to fill in, its result (questionnaires/views.py hands them
// to the app's shell; the server answers 404 for a questionnaire the person does not have).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { FillPage, ListPage, ResultPage } from "./Pages";

export function questionnairesRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/questionnaires/", component: ListPage });
}

export function questionnaireRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/questionnaires/$key/",
    component: function FillRoute() {
      return <FillPage name={route.useParams().key} />;
    },
  });
  return route;
}

export function questionnaireResultRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/questionnaires/$key/result/",
    component: function ResultRoute() {
      return <ResultPage name={route.useParams().key} />;
    },
  });
  return route;
}
