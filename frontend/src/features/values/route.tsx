// The address of "My values": /values/ (health/urls.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { ValuePage } from "./ValuePage";
import { ValuesPage } from "./ValuesPage";

export function valuesRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/", component: ValuesPage });
}

/** One value: /values/value/<code>/ (the server answers 404 when the person has no such value). */
export function valueRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/values/value/$code/",
    component: function ValueRoute() {
      const { code } = route.useParams();
      return <ValuePage code={code} />;
    },
  });
  return route;
}
