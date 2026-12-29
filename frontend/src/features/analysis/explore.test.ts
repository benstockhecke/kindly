import { describe, expect, it } from "vitest";
import type { Choices, Named } from "./boards";
import { clampWindow, configuration, ready, startView, switched, ticked, zoomAround } from "./explore";

const day = (text: string) => Date.parse(`${text}T00:00:00Z`);
const FIRST = day("2026-01-01");
const LAST = day("2026-12-12");
const choices = {
  values: [
    { code: "obs:loinc:40443-4", name: "Ruhepuls", about: "", area: "Herz" },
    { code: "hrv", name: "HRV", about: "", area: "Herz" },
    { code: "steps", name: "Schritte", about: "", area: "Bewegung" },
  ],
  limits: { charts: 12, values: 2, periods: 4 },
} as unknown as Choices;
const named: Named[] = [{ key: "p1", id: 1, name: "Urlaub", start: "2026-08-01", end: "2026-08-20", own: true }];

describe("the time window of exploring", () => {
  it("stays inside the person's data, at least a week long", () => {
    expect(clampWindow(day("2026-12-01"), day("2026-12-31"), FIRST, LAST)).toEqual({
      start: "2026-11-12",
      end: "2026-12-12",
    });
    expect(clampWindow(day("2025-06-01"), day("2025-06-30"), FIRST, LAST)).toEqual({
      start: "2026-01-01",
      end: "2026-01-30",
    });
    expect(clampWindow(day("2026-06-10"), day("2026-06-11"), FIRST, LAST)).toEqual({
      start: "2026-06-10",
      end: "2026-06-17",
    });
    expect(clampWindow(day("2020-01-01"), day("2030-01-01"), FIRST, LAST)).toEqual({
      start: "2026-01-01",
      end: "2026-12-12",
    });
  });

  it("zooms around a day that stays where it is", () => {
    const window = { start: "2026-06-01", end: "2026-06-29" };
    expect(zoomAround(window, day("2026-06-15"), 0.5, FIRST, LAST)).toEqual({ start: "2026-06-08", end: "2026-06-22" });
    expect(zoomAround(window, day("2026-06-01"), 2, FIRST, LAST)).toEqual({ start: "2026-06-01", end: "2026-07-27" });
  });
});

describe("how exploring starts", () => {
  it("takes up what was kept, as far as it still fits", () => {
    const kept = JSON.stringify({
      codes: ["gone", "steps", "hrv", "obs:loinc:40443-4"],
      view: "box",
      smooth: 7,
      zoom: 3,
    });
    const view = startView(kept, choices, {}, FIRST, LAST);
    expect(view.codes).toEqual(["steps", "hrv"]); // unknown values go, at most as many as a chart takes
    expect(view).toMatchObject({ view: "box", smooth: 7, window: { start: "2026-09-14", end: "2026-12-12" } });
    expect(startView("{nonsense", choices, {}, FIRST, LAST).codes).toEqual(["obs:loinc:40443-4"]); // a fresh start
  });

  it("shows what a card of the analyses asked for", () => {
    expect(startView("", choices, { pattern: "steps" }, FIRST, LAST)).toMatchObject({
      codes: ["steps"],
      view: "pattern",
      window: { start: "2026-01-01", end: "2026-12-12" },
    });
    expect(startView("", choices, { trend: "hrv", days: 90 }, FIRST, LAST)).toMatchObject({
      codes: ["hrv"],
      view: "line",
      trend: true,
      ma: [7],
      window: { start: "2026-09-14", end: "2026-12-12" },
    });
    expect(startView("", choices, { trend: "hrv", days: 0 }, FIRST, LAST)).toMatchObject({
      ma: [28],
      window: { start: "2026-01-01", end: "2026-12-12" },
    });
    expect(startView("", choices, { pattern: "unknown" }, FIRST, LAST).view).toBe("line");
  });
});

describe("what the server is asked for", () => {
  const view = startView("", choices, {}, FIRST, LAST);

  it("a line with the table of its values, compared with the year before or a named period", () => {
    const asked = configuration(
      { ...view, codes: ["hrv", "steps"], compare: "year", smooth: 7, ma: [28], trend: true },
      named,
    );
    expect(asked.periods).toEqual([
      { start: "2026-09-14", end: "2026-12-12" },
      { start: "2025-09-14", end: "2025-12-12" },
    ]);
    expect(asked.charts[0]).toMatchObject({
      id: "c1",
      type: "line",
      values: [
        { f: "hrv", t: "avg", w: 7 },
        { f: "steps", t: "avg", w: 7 },
      ],
      ma: [28],
      trend: true,
    });
    expect(asked.charts[1]).toMatchObject({ id: "c2", type: "table", group: "period" });
    expect(configuration({ ...view, compare: "p1" }, named).periods[1]).toEqual({
      start: "2026-08-01",
      end: "2026-08-20",
      name: "Urlaub",
    });
  });

  it("X against Y takes the first two values; a pattern one value over one period", () => {
    const scatter = configuration({ ...view, view: "scatter", codes: ["hrv", "steps"], lag: 1 }, named);
    expect(scatter.charts[0]).toMatchObject({
      type: "scatter",
      x: { f: "hrv", t: "none" },
      values: [{ f: "steps", t: "none" }],
      lag: 1,
    });
    expect(ready({ ...view, view: "scatter", codes: ["hrv"] })).toBe(false);
    const pattern = configuration(
      { ...view, view: "pattern", codes: ["hrv", "steps"], patternOf: 1, compare: "year" },
      named,
    );
    expect(pattern.periods).toHaveLength(1);
    expect(pattern.charts).toEqual([
      { id: "c1", filter: "all", width: 3, type: "pattern", values: [{ f: "steps", t: "none" }] },
    ]);
    expect(configuration({ ...view, view: "box", group: "week" }, named).charts[0]).toMatchObject({
      type: "box",
      group: "week",
    });
  });
});

describe("the views that show one value", () => {
  const base = startView("", choices, {}, FIRST, LAST);

  it("keep only the value clicked last ticked (request, 2026-12-17", () => {
    const pattern = { ...base, view: "pattern", codes: ["steps"] };
    expect(ticked(pattern, "hrv", true, 4)).toEqual({ codes: ["hrv"], patternOf: 0 });
    expect(ticked({ ...base, view: "line", codes: ["steps"] }, "hrv", true, 4)).toEqual({ codes: ["steps", "hrv"] });
  });

  it("keep the value clicked last when switching to them", () => {
    const two = { ...base, view: "line", codes: ["steps", "hrv"] };
    expect(switched(two, "pattern")).toEqual({ view: "pattern", codes: ["hrv"], patternOf: 0 });
    expect(switched(two, "box")).toEqual({ view: "box" });
  });
});
