// The addresses of the tools of the diary's topics: the skills kit and the breathing exercise (frame "skills"),
// the crisis plan, the activities. mind/views.py hands them to the app's shell.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { ActivitiesPage } from "./ActivitiesPage";
import { BreathePage } from "./BreathePage";
import { CrisisPage } from "./CrisisPage";
import { SkillsPage } from "./SkillsPage";

export const skillsRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/mind/tension/skills/", component: SkillsPage });
export const breatheRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/mind/tension/breathe/", component: BreathePage });
export const crisisRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/mind/crisis/", component: CrisisPage });
export const activitiesRoute = (parent: AnyRoute) =>
  createRoute({ getParentRoute: () => parent, path: "/mind/activation/activities/", component: ActivitiesPage });
