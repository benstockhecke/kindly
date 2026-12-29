// The addresses of the data sources: the overview, one source, and the questions before something is connected,
// removed or deleted (sources/views.py hands them to the app's shell, one frame; those that change something ask
// for a fresh sign-in there). /sources/<source>/upload/ stays a page of the server.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { AskPage } from "./AskPage";
import { SourcePage, SourcesPage } from "./Pages";

/** [the path under /sources/$source/, what is asked there, the name of the parameter that says which item] */
const QUESTIONS: [path: string, what: string, item: string][] = [
  ["connect/", "connect", ""],
  ["disconnect/", "disconnect", ""],
  ["delete-data/", "delete-data", ""],
  ["data-types/$data_type/delete/", "delete-type", "data_type"],
  ["devices/add/", "device-add", ""],
  ["devices/$device_id/remove/", "device-remove", "device_id"],
  ["place/", "place", ""],
];

export function sourceRoutes(parent: AnyRoute) {
  const source = createRoute({
    getParentRoute: () => parent,
    path: "/sources/$source/",
    component: function SourceRoute() {
      return <SourcePage source={source.useParams().source} />;
    },
  });
  const questions = QUESTIONS.map(([path, what, item]) => {
    const route = createRoute({
      getParentRoute: () => parent,
      path: `/sources/$source/${path}`,
      component: function AskRoute() {
        const params = route.useParams() as Record<string, string>;
        return <AskPage asked={{ source: params.source ?? "", what, item: item ? (params[item] ?? "") : "" }} />;
      },
    });
    return route;
  });
  return [
    createRoute({ getParentRoute: () => parent, path: "/sources/", component: SourcesPage }),
    source,
    ...questions,
  ];
}
