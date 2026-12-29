// The address of the night's page: /values/nights/<day>/ (health/urls.py hands it to the app's shell).
import { type AnyRoute, createRoute, notFound } from "@tanstack/react-router";
import { NIGHT_PATH, NightPage } from "./NightPage";
import { NIGHTS_PATH, NightsPage } from "./NightsPage";

const DAY = /^\d{4}-\d{2}-\d{2}$/;

export function nightRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: NIGHT_PATH,
    params: {
      parse: (raw: { day: string }) => {
        if (!DAY.test(raw.day) || Number.isNaN(new Date(`${raw.day}T00:00:00Z`).getTime())) throw notFound();
        return raw;
      },
    },
    component: function NightRoute() {
      const { day } = route.useParams();
      return <NightPage day={day} />;
    },
  });
  return route;
}

/** The list of nights: /values/nights/. */
export function nightsRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: NIGHTS_PATH, component: NightsPage });
}
