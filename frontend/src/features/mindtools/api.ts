// The tools of the topics of the diary (the contract: /api/v1/mind; server: src/mind/api.py, logic:
// src/mind/views.py: skills_data, act_skills, crisis_data, save_crisis, activities_data, act_activities).
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";
import type { components } from "../../api/schema";

export type Kit = components["schemas"]["SkillsKit"];
export type Skill = components["schemas"]["SkillShown"];
export type Crisis = components["schemas"]["CrisisPlan"];
export type ActivitiesData = components["schemas"]["Activities"];
export type Activity = components["schemas"]["ActivityShown"];
export const SKILLS_KEY = ["mind", "skills"] as const;
export const CRISIS_KEY = ["mind", "crisis"] as const;
export const ACTIVITIES_KEY = ["mind", "activities"] as const;

export function skillsQuery() {
  return queryOptions({ queryKey: SKILLS_KEY, queryFn: () => unwrap(api.GET("/api/v1/mind/skills")) });
}

export function addSkill(name: string, zone: string) {
  return unwrap(api.POST("/api/v1/mind/skills", { body: { name, zone } }));
}

export function saveLimits(mid: number, high: number) {
  return unwrap(api.PUT("/api/v1/mind/skills/limits", { body: { mid, high } }));
}

export function actOnSkill(key: string, action: "kit_in" | "kit_out" | "remove") {
  return unwrap(api.POST("/api/v1/mind/skills/{key}/{action}", { params: { path: { key, action } } }));
}

export function crisisQuery() {
  return queryOptions({ queryKey: CRISIS_KEY, queryFn: () => unwrap(api.GET("/api/v1/mind/crisis")) });
}

export function saveCrisis(sections: Record<string, string>) {
  return unwrap(api.PUT("/api/v1/mind/crisis", { body: { sections } }));
}

export function activitiesQuery() {
  return queryOptions({ queryKey: ACTIVITIES_KEY, queryFn: () => unwrap(api.GET("/api/v1/mind/activities")) });
}

export function planActivity(title: string, day: string, area: string) {
  return unwrap(api.POST("/api/v1/mind/activities", { body: { title, day, area } }));
}

export function actOnActivity(
  key: string,
  action: "done" | "skipped" | "remove",
  pleasure: number | null,
  mastery: number | null,
) {
  return unwrap(
    api.POST("/api/v1/mind/activities/{key}/{action}", {
      params: { path: { key, action } },
      body: { pleasure, mastery },
    }),
  );
}
