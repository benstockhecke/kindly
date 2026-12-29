// The addresses of the analyses: the overview, all suggestions, energy and weight, an analysis with own choices
// and one result (analysis/views.py hands them to the app's shell, one frame), the trends tab,
// exploring and a tab of the workspace (each a frame of its own).
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { BoardPage } from "./BoardPage";
import { ExplorePage } from "./ExplorePage";
import type { Asked } from "./explore";
import { OverviewPage } from "./OverviewPage";
import { AdvicePage, EnergyWeightPage, RecipePage, RunPage } from "./Pages";
import { TrendsPage } from "./TrendsPage";

export function analysisRoutes(parent: AnyRoute) {
  const recipe = createRoute({
    getParentRoute: () => parent,
    path: "/analysis/new/$key/",
    component: function RecipeRoute() {
      return <RecipePage name={recipe.useParams().key} />;
    },
  });
  const run = createRoute({
    getParentRoute: () => parent,
    path: "/analysis/run/$pk/",
    component: function RunRoute() {
      return <RunPage pk={Number(run.useParams().pk)} />;
    },
  });
  return [
    createRoute({ getParentRoute: () => parent, path: "/analysis/", component: OverviewPage }),
    createRoute({ getParentRoute: () => parent, path: "/analysis/advice/", component: AdvicePage }),
    createRoute({ getParentRoute: () => parent, path: "/analysis/energy/", component: EnergyWeightPage }),
    recipe,
    run,
  ];
}

/** The trends tab, a frame of its own: it fills the window. */
export function trendsRoute(parent: AnyRoute) {
  return createRoute({ getParentRoute: () => parent, path: "/analysis/trends/", component: TrendsPage });
}

/** A tab of the workspace, a frame of its own: going to another tab loads the page. */
export function boardRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/analysis/tab/$pk/",
    component: function BoardRoute() {
      return <BoardPage pk={Number(route.useParams().pk)} />;
    },
  });
  return route;
}

/** What a card of the analyses asks exploring to show: "?pattern=<value>" or "?trend=<value>&days=<n>". */
export function readAsked(search: Record<string, unknown>): Asked {
  const text = (value: unknown) => (typeof value === "string" && value ? value : undefined);
  const days = Number(search.days);
  const [pattern, trend] = [text(search.pattern), text(search.trend)];
  return {
    ...(pattern ? { pattern } : {}),
    ...(trend ? { trend, ...(Number.isFinite(days) && search.days !== undefined ? { days } : {}) } : {}),
  };
}

/** Exploring, a frame of its own. */
export function exploreRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/analysis/explore/",
    validateSearch: readAsked,
    component: function ExploreRoute() {
      const navigate = route.useNavigate();
      return (
        <ExplorePage
          asked={route.useSearch()}
          onStarted={() => void navigate({ to: "/analysis/explore/", search: {}, replace: true })}
        />
      );
    },
  });
  return route;
}
