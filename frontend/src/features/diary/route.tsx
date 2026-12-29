// The addresses of the diary: today (/mind/diary/, "?review=1" opens the look back), the month
// (/mind/diary/history/, "?m=2026-11"), one day (/mind/diary/day/<day>/) and the weekly card
// (/mind/diary/week/, "?w=-1"). mind/views.py hands them to the app's shell.
import { type AnyRoute, createRoute } from "@tanstack/react-router";
import { DayPage, MonthPage, WeekPage } from "./HistoryPages";
import { TodayPage } from "./TodayPage";

export function diaryRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/mind/diary/",
    validateSearch: (search: Record<string, unknown>): { review?: 1 } =>
      String(search.review) === "1" ? { review: 1 } : {},
    component: function DiaryRoute() {
      return <TodayPage review={route.useSearch().review === 1} />;
    },
  });
  return route;
}

export function diaryMonthRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/mind/diary/history/",
    validateSearch: (search: Record<string, unknown>): { m?: string } =>
      typeof search.m === "string" && /^\d{4}-\d{2}$/.test(search.m) ? { m: search.m } : {},
    component: function DiaryMonthRoute() {
      return <MonthPage m={route.useSearch().m ?? ""} />;
    },
  });
  return route;
}

export function diaryDayRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/mind/diary/day/$day/",
    component: function DiaryDayRoute() {
      return <DayPage day={route.useParams().day} />;
    },
  });
  return route;
}

export function diaryWeekRoute(parent: AnyRoute) {
  const route = createRoute({
    getParentRoute: () => parent,
    path: "/mind/diary/week/",
    validateSearch: (search: Record<string, unknown>): { w?: number } => {
      const weeks = Number(search.w);
      return search.w !== undefined && Number.isInteger(weeks) && weeks < 0 ? { w: Math.max(-52, weeks) } : {};
    },
    component: function DiaryWeekRoute() {
      return <WeekPage w={route.useSearch().w ?? 0} />;
    },
  });
  return route;
}
