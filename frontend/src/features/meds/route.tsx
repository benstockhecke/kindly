// The addresses of the medications (/medications/) and the supplements (/medications/supplements/), each with
// "?edit=<uid>" or "?add=medication|supplement" for the form (meds/views.py hands both to the app's shell).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import type { Kind } from "./api";
import { MedsPage, type MedsSearch } from "./MedsPage";

const UID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;

export function readSearch(search: Record<string, unknown>): MedsSearch {
  const found: MedsSearch = {};
  if (typeof search.edit === "string" && UID.test(search.edit)) found.edit = search.edit;
  else if (search.add === "medication" || search.add === "supplement") found.add = search.add;
  if (typeof search.day === "string" && /^\d{4}-\d{2}-\d{2}$/.test(search.day)) found.day = search.day;
  return found;
}

function medsPage(parent: AnyRoute, path: "/medications/" | "/medications/supplements/", only: Kind) {
  const route = createRoute({
    getParentRoute: () => parent,
    path,
    validateSearch: readSearch,
    component: function MedsRoute() {
      return <MedsPage only={only} search={route.useSearch()} />;
    },
  });
  return route;
}

export const medsRoute = (parent: AnyRoute) => medsPage(parent, "/medications/", "medication");
export const supplementsRoute = (parent: AnyRoute) => medsPage(parent, "/medications/supplements/", "supplement");
