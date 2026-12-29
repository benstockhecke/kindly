// The analyses (the contract: /api/v1/analysis; server: src/analysis/api.py, logic: src/analysis/views.py).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Overview = components["schemas"]["AnalysisOverview"];
export type Suggestion = components["schemas"]["Suggestion"];
export type Recipe = components["schemas"]["RecipeForm"];
export type Run = components["schemas"]["RunPage"];
export type Tab = components["schemas"]["AnalysisTab"];

export const ANALYSIS_KEY = ["analysis"] as const;

export function overviewQuery() {
  return queryOptions({ queryKey: [...ANALYSIS_KEY, "overview"], queryFn: () => unwrap(api.GET("/api/v1/analysis")) });
}

export function adviceQuery() {
  return queryOptions({
    queryKey: [...ANALYSIS_KEY, "advice"],
    queryFn: () => unwrap(api.GET("/api/v1/analysis/advice")),
    staleTime: 60 * 60 * 1000, // the same for everybody, changes with a release
  });
}

export function energyQuery() {
  return queryOptions({
    queryKey: [...ANALYSIS_KEY, "energy"],
    queryFn: () => unwrap(api.GET("/api/v1/analysis/energy")),
  });
}

export function recipeQuery(key: string) {
  return queryOptions({
    queryKey: [...ANALYSIS_KEY, "recipe", key],
    queryFn: () => unwrap(api.GET("/api/v1/analysis/recipes/{key}", { params: { path: { key } } })),
  });
}

const PENDING_EVERY = 5000; // the worker is at it: ask again, as the old page reloaded itself

export function runQuery(pk: number) {
  return queryOptions({
    queryKey: [...ANALYSIS_KEY, "run", pk],
    queryFn: () => unwrap(api.GET("/api/v1/analysis/runs/{pk}", { params: { path: { pk } } })),
    refetchInterval: (query) => (query.state.data?.pending ? PENDING_EVERY : false),
  });
}

export function orderAnalysis(key: string, values: Record<string, string>) {
  return unwrap(api.POST("/api/v1/analysis/recipes/{key}", { params: { path: { key } }, body: { values } }));
}

export function deleteRun(pk: number) {
  return unwrap(api.DELETE("/api/v1/analysis/runs/{pk}", { params: { path: { pk } } }));
}

export function newTab() {
  return unwrap(api.POST("/api/v1/analysis/tabs"));
}

export function findingTab(finding: { x: string; y: string; lag: number }) {
  return unwrap(api.POST("/api/v1/analysis/tabs/finding", { body: finding }));
}

export function energyTab() {
  return unwrap(api.POST("/api/v1/analysis/energy/tab"));
}

export type Trends = components["schemas"]["TrendsPage"];
export type Watched = { code: string; days: number };

export function trendsQuery() {
  return queryOptions({
    queryKey: [...ANALYSIS_KEY, "trends"],
    queryFn: () => unwrap(api.GET("/api/v1/analysis/trends")),
  });
}

export function saveTrends(items: Watched[]) {
  return unwrap(
    api.PUT("/api/v1/analysis/trends", { body: { items: items.map(({ code, days }) => ({ code, days, name: "" })) } }),
  );
}

export function saveSize(size: number) {
  return unwrap(api.PUT("/api/v1/analysis/trends/size", { body: { size } }));
}

/** What a configuration of charts shows, without storing it (analysis/boards.py computes). */
export function chartData(config: unknown, signal?: AbortSignal) {
  return unwrap(api.POST("/api/v1/analysis/charts", { body: { config }, signal: signal ?? null }));
}

export type Board = components["schemas"]["BoardPage"];
export type Explore = components["schemas"]["ExplorePage"];

export function boardQuery(pk: number) {
  return queryOptions({
    queryKey: [...ANALYSIS_KEY, "tab", pk],
    queryFn: () => unwrap(api.GET("/api/v1/analysis/tabs/{pk}", { params: { path: { pk } } })),
  });
}

export function boardCharts(pk: number) {
  return unwrap(api.GET("/api/v1/analysis/tabs/{pk}/charts", { params: { path: { pk } } }));
}

/** Stores the tab as it is now; the answer: the settings as checked and what the charts show. */
export function saveBoard(pk: number, config: unknown) {
  return unwrap(api.PUT("/api/v1/analysis/tabs/{pk}", { params: { path: { pk } }, body: { config } }));
}

export function renameBoard(pk: number, name: string) {
  return unwrap(api.PATCH("/api/v1/analysis/tabs/{pk}", { params: { path: { pk } }, body: { name } }));
}

export function deleteBoard(pk: number) {
  return unwrap(api.DELETE("/api/v1/analysis/tabs/{pk}", { params: { path: { pk } } }));
}

export function exploreQuery() {
  return queryOptions({
    queryKey: [...ANALYSIS_KEY, "explore"],
    queryFn: () => unwrap(api.GET("/api/v1/analysis/explore")),
  });
}

export function keepExploration(config: unknown, name: string) {
  return unwrap(api.POST("/api/v1/analysis/explore/tab", { body: { config, name } }));
}

export function addPeriod(period: { name: string; start: string; end: string }) {
  return unwrap(api.POST("/api/v1/analysis/periods", { body: period }));
}

export function deletePeriod(pk: number) {
  return unwrap(api.DELETE("/api/v1/analysis/periods/{pk}", { params: { path: { pk } } }));
}
