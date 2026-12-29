// The addresses of the hub pages: /enter/, /topics/ and the page of one topic /topics/<key>/ (home/hubs.py
// hands them to the app's shell; every topic has its fixed address on the server).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { EntryPage, TopicsPage } from "./Pages";
import { ThemePage } from "./ThemePage";

export function entryRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/enter/", component: EntryPage });
}

export function topicsRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/topics/", component: TopicsPage });
}

export function themeRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/topics/$key/",
    component: function ThemeRoute() {
      return <ThemePage name={route.useParams().key} />;
    },
  });
  return route;
}
