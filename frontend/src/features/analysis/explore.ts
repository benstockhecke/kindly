// Exploring freely (ADR-0023), the part without a screen: what the person chose (kept in the browser, no values),
// the time window with its limits, and the configuration the server is asked for (analysis/boards.py computes;
// nothing is stored).
import { type Choices, DAY, iso, type Named, type Settings, toTime, type Value } from "./boards";

export interface Window {
  start: string;
  end: string;
}
export interface View {
  codes: string[]; // the ticked values, in the order of their colours
  view: string; // "line", "scatter", "box", "hist", "calendar", "pattern"
  window: Window;
  smooth: number; // days of a rolling average; 1: the daily values
  lag: number;
  compare: string; // "", "year" or the key of a named period
  mark: string;
  scale: string;
  filter: string;
  res: string;
  group: string;
  patternOf: number; // which of the ticked values the pattern or calendar shows
  open: string[]; // the areas the person unfolded in the list
  ma: number[];
  trend: boolean;
  curve: boolean;
}
export interface Asked {
  pattern?: string; // from a card on "Discovered": this value's patterns
  trend?: string; // from the trend analysis: this value's trend ...
  days?: number; // ... over so many days (0: all data)
}

export const MIN_SPAN = 7; // days
const START_DAYS = 90;
const SHORT = 120;
const FIRST_CHOICE = ["obs:loinc:93832-4", "obs:loinc:41950-7", "obs:loinc:40443-4"]; // sleep, steps, resting pulse
const DEFAULTS = {
  view: "line",
  smooth: 1,
  lag: 0,
  compare: "",
  mark: "line",
  scale: "own",
  filter: "all",
  res: "day",
  group: "month",
  patternOf: 0,
  trend: false,
  curve: false,
};

/** A window inside the person's data, at least a week long, on whole days. */
export function clampWindow(start: number, end: number, first: number, last: number): Window {
  const span = Math.max(MIN_SPAN * DAY, Math.min(end - start, last - first));
  let from = start;
  let to = Math.max(end, start + span); // never shorter than a week, also in the middle of the data
  if (to > last) {
    to = last;
    from = to - span;
  }
  if (from < first) {
    from = first;
    to = Math.min(last, from + span);
  }
  return { start: iso(Math.round(from / DAY) * DAY), end: iso(Math.round(to / DAY) * DAY) };
}

/** The window made wider or narrower by ``factor`` around a day that stays where it is. */
export function zoomAround(window: Window, center: number, factor: number, first: number, last: number): Window {
  const [from, to] = [toTime(window.start), toTime(window.end)];
  const span = (to - from) * factor;
  const share = (center - from) / (to - from || 1);
  return clampWindow(center - share * span, center + (1 - share) * span, first, last);
}

/** How exploring starts: what was kept last time, as far as it still fits; or what a card of the analyses asked for. */
export function startView(kept: string, choices: Choices, asked: Asked, first: number, last: number): View {
  let stored: Partial<View> = {};
  try {
    stored = JSON.parse(kept || "{}") as Partial<View>;
  } catch {
    // a fresh start
  }
  const known = new Set(choices.values.map((value) => value.code));
  let codes = (Array.isArray(stored.codes) ? stored.codes : [])
    .filter((code) => known.has(code))
    .slice(0, choices.limits.values);
  if (!codes.length) codes = FIRST_CHOICE.filter((code) => known.has(code)).slice(0, 2);
  const firstValue = choices.values[0]?.code;
  if (!codes.length && firstValue) codes = [firstValue];
  const view: View = {
    ...DEFAULTS,
    ...stored,
    codes,
    open: Array.isArray(stored.open) ? stored.open : [],
    ma: Array.isArray(stored.ma) ? stored.ma : [],
    window:
      stored.window?.start && stored.window.end
        ? stored.window
        : { start: iso(Math.max(first, last - (START_DAYS - 1) * DAY)), end: iso(last) },
  };
  if (asked.pattern && known.has(asked.pattern))
    return {
      ...view,
      codes: [asked.pattern],
      view: "pattern",
      patternOf: 0,
      window: { start: iso(first), end: iso(last) },
    };
  if (asked.trend && known.has(asked.trend)) {
    const back = asked.days ?? 365;
    const start = back ? Math.max(first, last - (back - 1) * DAY) : first;
    return {
      ...view,
      codes: [asked.trend],
      view: "line",
      trend: true,
      smooth: 1,
      ma: [back && back <= SHORT ? 7 : 28],
      window: { start: iso(start), end: iso(last) },
    };
  }
  return view;
}

/** Whether enough is ticked for the chosen kind of chart. */
export const ready = (view: View) => (view.view === "scatter" ? view.codes.length >= 2 : view.codes.length >= 1);

/** What the server is asked to compute for the view: the chart, and under a line or a scatter the table of its values. */
export function configuration(view: View, named: Named[]): Settings {
  const periods: Settings["periods"] = [{ start: view.window.start, end: view.window.end }];
  if (view.compare === "year")
    periods.push({ start: iso(toTime(view.window.start) - 365 * DAY), end: iso(toTime(view.window.end) - 365 * DAY) });
  const other = named.find((period) => period.key === view.compare);
  if (other) periods.push({ start: other.start, end: other.end, name: other.name });
  const value = (code: string): Value =>
    view.smooth > 1 ? { f: code, t: "avg", w: view.smooth } : { f: code, t: "none" };
  const base = { id: "c1", filter: view.filter, width: 3 };
  if (view.view === "pattern" || view.view === "calendar") {
    const code = view.codes[view.patternOf] ?? view.codes[0] ?? "";
    return {
      periods: periods.slice(0, view.view === "pattern" ? 1 : 2),
      charts: [{ ...base, type: view.view, values: [value(code)] }],
    };
  }
  if (view.view === "box" || view.view === "hist")
    return { periods, charts: [{ ...base, type: view.view, values: view.codes.map(value), group: view.group }] };
  const codes = view.view === "scatter" ? view.codes.slice(0, 2) : view.codes;
  const main =
    view.view === "scatter"
      ? { ...base, type: "scatter", x: value(view.codes[0] ?? ""), values: [value(view.codes[1] ?? "")], lag: view.lag }
      : {
          ...base,
          type: "line",
          values: view.codes.map(value),
          mark: view.mark,
          scale: view.scale,
          res: view.res,
          ma: view.ma,
          trend: view.trend,
          curve: view.curve,
        };
  return {
    periods,
    charts: [
      main,
      { id: "c2", type: "table", values: codes.map(value), group: "period", filter: view.filter, width: 3 },
    ],
  };
}

/** Views that show one value: only the value clicked last stays ticked (request, 2026-12-17: "immer nur der zuletzt
 * angeklickte aktiv"). */
const ONE_VALUE = new Set(["pattern", "calendar"]);

/** The values after ticking or unticking one: one only in the views that show one, else up to ``most``. */
export function ticked(view: View, code: string, on: boolean, most: number): Partial<View> {
  if (!on) return { codes: view.codes.filter((other) => other !== code), patternOf: 0 };
  if (ONE_VALUE.has(view.view)) return { codes: [code], patternOf: 0 };
  return { codes: view.codes.length < most ? [...view.codes, code] : view.codes };
}

/** Switching to a view that shows one value keeps the value clicked last. */
export function switched(view: View, next: string): Partial<View> {
  if (!ONE_VALUE.has(next) || view.codes.length <= 1) return { view: next };
  return { view: next, codes: view.codes.slice(-1), patternOf: 0 };
}
