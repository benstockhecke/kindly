// The address of the headache diary: /headache/ with "?d=<day>" for the day whose attacks are listed
// (headache/views.py hands it to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { HeadachePage } from "./HeadachePage";

export function headacheRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/headache/",
    validateSearch: (search: Record<string, unknown>): { d?: string } =>
      typeof search.d === "string" && /^\d{4}-\d{2}-\d{2}$/.test(search.d) ? { d: search.d } : {},
    component: function HeadacheRoute() {
      return <HeadachePage d={route.useSearch().d ?? ""} />;
    },
  });
  return route;
}
