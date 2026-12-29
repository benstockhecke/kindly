// The addresses of the documents: the list (/documents/ with "?category=<kind>") and one document
// (/documents/<uid>/); documents/views.py hands both to the app's shell. The file itself stays the server's.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { DocPage } from "./DocPage";
import { ListPage } from "./ListPage";

export function readSearch(search: Record<string, unknown>): { category?: string } {
  return typeof search.category === "string" && /^[a-z]{1,20}$/.test(search.category)
    ? { category: search.category }
    : {};
}

export function documentsRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/documents/",
    validateSearch: readSearch,
    component: function DocumentsRoute() {
      return <ListPage category={route.useSearch().category ?? ""} />;
    },
  });
  return route;
}

export function documentRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/documents/$uid/",
    component: function DocumentRoute() {
      return <DocPage uid={route.useParams().uid} />;
    },
  });
  return route;
}
