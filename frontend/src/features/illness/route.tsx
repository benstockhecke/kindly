// The address of acute illness: /ill/ with "?d=<day>" for the day shown in the form (illness/views.py hands it to
// the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { IllnessPage } from "./IllnessPage";

export function illnessRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/ill/",
    validateSearch: (search: Record<string, unknown>): { d?: string; e?: string } => ({
      ...(typeof search.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(search.d) ? { d: search.d } : {}),
      ...(typeof search.e === "string" && /^[\w-]{1,40}$/.test(search.e) ? { e: search.e } : {}), // an entry changed
    }),
    component: function IllnessRoute() {
      const search = route.useSearch();
      return <IllnessPage d={search.d ?? ""} e={search.e ?? ""} />;
    },
  });
  return route;
}
