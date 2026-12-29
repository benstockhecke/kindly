// Goals and self-experiments (the contract: /api/v1/goals; server: src/goals/api.py, logic: src/goals/views.py:
// goals_page, experiments_page, act_goal, act_experiment).
import { keepPreviousData, queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type GoalsData = components["schemas"]["GoalsPage"];
export type Goal = components["schemas"]["GoalShown"];
export type Trial = components["schemas"]["TrialShown"];
export type TrialsData = components["schemas"]["TrialsPage"];
export type Choices = components["schemas"]["ConceptChoices"];
export type TrialIn = components["schemas"]["TrialIn"];
export const GOALS_KEY = ["goals"] as const;
export const TRIALS_KEY = ["goals", "experiments"] as const;

export function goalsQuery() {
  return queryOptions({ queryKey: [...GOALS_KEY, "list"], queryFn: () => unwrap(api.GET("/api/v1/goals")) });
}

/** The self-experiments; ``preset`` fills the form with a ready-made one. */
export function trialsQuery(preset: string) {
  return queryOptions({
    queryKey: [...TRIALS_KEY, preset],
    queryFn: () => unwrap(api.GET("/api/v1/goals/experiments", { params: { query: { preset } } })),
    placeholderData: keepPreviousData, // the page stays while another preset loads
  });
}

export function setGoal(concept: string, target: string, by_date: string) {
  return unwrap(api.POST("/api/v1/goals", { body: { concept, target, by_date } }));
}

export function dropGoal(id: number) {
  return unwrap(api.DELETE("/api/v1/goals/{pk}", { params: { path: { pk: id } } }));
}

export function startTrial(body: TrialIn) {
  return unwrap(api.POST("/api/v1/goals/experiments", { body }));
}

export function dropTrial(uid: string) {
  return unwrap(api.DELETE("/api/v1/goals/experiments/{uid}", { params: { path: { uid } } }));
}
