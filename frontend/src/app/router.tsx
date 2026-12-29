// The app's addresses (ADR-0162). Every feature brings its route; this file only hangs them together. The list
// must match the server's (shared/routes.json, written by `manage.py app_routes`): tests on both sides compare.

import { createRootRoute, createRouter, Outlet } from "@tanstack/react-router";
import { analysisRoutes, boardRoute, exploreRoute, trendsRoute } from "../features/analysis/route";
import { calendarRoute } from "../features/calendar/route";
import { carePlanRoute } from "../features/careplan/route";
import { drinksRoute, smokefreeRoute } from "../features/consumption/route";
import { contactsRoute } from "../features/contacts/route";
import { diaryDayRoute, diaryMonthRoute, diaryRoute, diaryWeekRoute } from "../features/diary/route";
import { documentRoute, documentsRoute } from "../features/documents/route";
import { energyRoute } from "../features/energy/route";
import { focusRoute } from "../features/focus/route";
import { glucoseRoute } from "../features/glucose/route";
import { goalsRoute, trialsRoute } from "../features/goals/route";
import { headacheRoute } from "../features/headache/route";
import { startRoute } from "../features/home/route";
import { entryRoute, themeRoute, topicsRoute } from "../features/hubs/route";
import { illnessRoute } from "../features/illness/route";
import { medsRoute, supplementsRoute } from "../features/meds/route";
import { activitiesRoute, breatheRoute, crisisRoute, skillsRoute } from "../features/mindtools/route";
import { modulesRoute } from "../features/modules/route";
import { monthRoute } from "../features/month/route";
import { entriesRoute, habitsRoute, mealsRoute } from "../features/mydata/route";
import { nightRoute, nightsRoute } from "../features/night/route";
import { offlineRoute } from "../features/offline/route";
import { ownRoute } from "../features/own/route";
import { peopleRoute } from "../features/people/route";
import { questionnaireResultRoute, questionnaireRoute, questionnairesRoute } from "../features/questionnaires/route";
import { recoveryPlanRoute, recoveryRoute } from "../features/recovery/route";
import { remindersRoute } from "../features/reminders/route";
import { labEditRoute, labNewRoute, labRoute, linkingRoute, sourceOrderRoute } from "../features/rules/route";
import { checkupsRoute, menRoute, pressureRoute, sleepDiaryRoute } from "../features/selfcare/route";
import { messageRoutes, sharingRoutes } from "../features/sharing/route";
import { shiftsRoute } from "../features/shifts/route";
import { sourceRoutes } from "../features/sources/route";
import { exerciseRoute, exercisesRoute, stressRoute } from "../features/stress/route";
import { trainingsRoute } from "../features/training/route";
import { valueRoute, valuesRoute } from "../features/values/route";
import { emergencyRoute, reportRoute } from "../features/visit/route";
import { menopauseRoute, womenRoute } from "../features/women/route";
import { inThisFrame } from "./frames";
import { translator } from "./i18n";
import { messages } from "./messages";

const t = translator(messages);

const root = createRootRoute({
  component: Outlet,
  // a page of another frame has other tabs above it: the server builds them, so the page is loaded whole
  beforeLoad: async ({ location, preload }) => {
    if (preload || inThisFrame(location.pathname)) return;
    window.location.assign(location.href);
    await new Promise(() => {}); // nothing more to do here: the browser is leaving
  },
  notFoundComponent: () => (
    <p>
      {t("notFound")} <a href="/">{t("toStart")}</a>
    </p>
  ),
});

const tree = root.addChildren([
  startRoute(root),
  entryRoute(root),
  valuesRoute(root),
  valueRoute(root),
  ownRoute(root),
  monthRoute(root),
  topicsRoute(root),
  peopleRoute(root),
  contactsRoute(root),
  carePlanRoute(root),
  calendarRoute(root),
  medsRoute(root),
  supplementsRoute(root),
  reportRoute(root),
  emergencyRoute(root),
  documentsRoute(root),
  documentRoute(root),
  diaryRoute(root),
  diaryMonthRoute(root),
  diaryDayRoute(root),
  diaryWeekRoute(root),
  skillsRoute(root),
  breatheRoute(root),
  crisisRoute(root),
  activitiesRoute(root),
  stressRoute(root),
  exercisesRoute(root),
  exerciseRoute(root),
  headacheRoute(root),
  illnessRoute(root),
  glucoseRoute(root),
  focusRoute(root),
  energyRoute(root),
  shiftsRoute(root),
  drinksRoute(root),
  smokefreeRoute(root),
  recoveryRoute(root),
  recoveryPlanRoute(root),
  checkupsRoute(root),
  pressureRoute(root),
  menRoute(root),
  sleepDiaryRoute(root),
  womenRoute(root),
  menopauseRoute(root),
  themeRoute(root),
  goalsRoute(root),
  trialsRoute(root),
  remindersRoute(root),
  questionnairesRoute(root),
  questionnaireRoute(root),
  questionnaireResultRoute(root),
  trainingsRoute(root),
  habitsRoute(root),
  mealsRoute(root),
  entriesRoute(root),
  labRoute(root),
  labNewRoute(root),
  labEditRoute(root),
  sourceOrderRoute(root),
  linkingRoute(root),
  nightsRoute(root),
  nightRoute(root),
  ...analysisRoutes(root),
  trendsRoute(root),
  boardRoute(root),
  exploreRoute(root),
  ...sharingRoutes(root),
  ...messageRoutes(root),
  ...sourceRoutes(root),
  modulesRoute(root),
  offlineRoute(root),
]);

export function buildRouter() {
  return createRouter({ routeTree: tree, trailingSlash: "always", defaultPreload: "intent" });
}

export type AppRouter = ReturnType<typeof buildRouter>;

declare module "@tanstack/react-router" {
  interface Register {
    router: AppRouter;
  }
}

/** The addresses the app answers, in the server's notation ("/values/nights/$day/"). */
export function appPaths(): string[] {
  return Object.values(buildRouter().routesById)
    .filter((route) => route.id !== "__root__")
    .map((route) => route.fullPath);
}
