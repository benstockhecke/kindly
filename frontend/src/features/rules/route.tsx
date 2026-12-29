// The addresses of the pages about how kindly reads the data (health/urls.py hands them to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { LabEditPage, LabNewPage } from "./LabFormPage";
import { LabPage } from "./LabPage";
import { LinkingPage } from "./LinkingPage";
import { SourceOrderPage } from "./SourceOrderPage";

export function labRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/lab/", component: LabPage });
}

export function sourceOrderRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/source-order/", component: SourceOrderPage });
}

export function linkingRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/links/settings/", component: LinkingPage });
}

export function labNewRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/values/lab/new/", component: LabNewPage });
}

export function labEditRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/values/lab/$pk/",
    component: function LabEditRoute() {
      const { pk } = route.useParams();
      return <LabEditPage record={Number(pk)} />;
    },
  });
  return route;
}
