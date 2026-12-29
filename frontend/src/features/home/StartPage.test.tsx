import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Start, ValueBody } from "./api";
import { fitBody } from "./Grid";
import { fitted, flowed, PER_ROW, resolve, shownRows } from "./layout";
import { startRoute } from "./route";
import { draw, rolling, toPoints } from "./spark";

// Synthetic: sleep as a 7-day average with a rating, 30 days of values.
const series: [string, number][] = Array.from({ length: 30 }, (_, i) => [
  `2026-11-${String(i + 1).padStart(2, "0")}`,
  6.5 + (i % 5) * 0.2,
]);
const sleep: ValueBody = {
  kind: "value",
  name: "Schlafdauer",
  href: "/values/loinc:93832-4/",
  label: "7-Tage-Mittel",
  value: "7 h 12 min",
  tone: "good",
  words: "in deinem üblichen Bereich",
  guideline: "unter der Empfehlung",
  meta: "Letzte Nacht: 6 h 50 min",
  sentence: "Schlafdauer: 7-Tage-Mittel 7 h 12 min, in deinem üblichen Bereich.",
  usual: "6:29–7:08 h",
  days: 90,
  band: [6.48, 7.13],
  series,
  unit: "h",
  decimals: 1,
  duration: 60,
  clock: null,
};
const start: Start = {
  professional: false,
  greeting: "Guten Morgen, Pat",
  day_card: "Du hast diese Woche an fünf Tagen Tagebuch geschrieben.",
  statement: { overall: "Deine Werte liegen im üblichen Bereich.", notable: "", link: null },
  notices: [
    { kind: "calendar", count: 2, href: "/plan/" },
    { kind: "modules", count: 1, href: "/settings/modules/" },
  ],
  fixed: false,
  columns: 12,
  view_mode: "/view/",
  options: {
    concepts: [
      { value: "loinc:40443-4", label: "Ruhepuls" },
      { value: "loinc:93832-4", label: "Schlafdauer" },
    ],
    features: [{ label: "Schlaf", choices: [{ value: "obs:loinc:93832-4", label: "Schlafdauer" }] }],
    scales: [{ value: "general.mood", label: "Stimmung" }],
    normal: [],
    runs: [],
    board_charts: [],
    entries: [{ label: "Zusammengestellt", choices: [{ value: "body", label: "Gewicht und Körperfett" }] }],
    illness_fields: [{ value: "runny", label: "Schnupfen" }],
    calendars: [],
    task_places: [],
    chart_kinds: [
      { value: "line", label: "Verlauf" },
      { value: "box", label: "Boxplot" },
    ],
    groups: [{ value: "weekday", label: "Wochentag" }],
    periods: [30, 90, 180, 365],
    smoothing: [1, 7],
    ma_windows: [7, 28],
  },
  early: null,
  ill: null,
  news: null,
  intro: false,
  kinds: [
    { key: "value", name: "Wert", description: "Ein Wert mit Kurve", min: [2, 2], max: [4, 4] },
    { key: "today", name: "Heute", description: "Was heute ansteht", min: [3, 2], max: [12, 8] },
  ],
  widgets: [
    { id: "w1", type: "value", title: "Schlafdauer", x: 0, y: 0, w: 3, h: 3, phone: 1, settings: {}, body: sleep },
    { id: "w2", type: "value", title: "Wert", x: 3, y: 0, w: 3, h: 3, phone: 2, settings: {}, body: { kind: "empty" } },
    {
      id: "w3",
      type: "today",
      title: "Heute",
      x: 0,
      y: 3,
      w: 6,
      h: 4,
      phone: 3,
      settings: {},
      body: { kind: "pending" },
    },
  ],
};

function page() {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([startRoute(root)]),
    history: createMemoryHistory({ initialEntries: ["/"] }),
    trailingSlash: "always",
  });
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queries}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

function answer(body: unknown) {
  return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
}

describe("the start page", () => {
  let served: Start = start;
  beforeEach(() => {
    served = start;
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => answer(served)),
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("greets, says what waits and places the widgets on the grid", async () => {
    page();
    expect(await screen.findByRole("heading", { level: 1, name: "Guten Morgen, Pat" })).toBeTruthy();
    expect(screen.getByText("Deine Werte liegen im üblichen Bereich.")).toBeTruthy();
    expect(screen.getByText(/2 Vorschläge für deinen Kalender warten/)).toBeTruthy();
    expect(screen.getByText(/Wofür möchtest du kindly nutzen/)).toBeTruthy();
    const widgets = document.querySelectorAll("section.widget");
    expect(widgets.length).toBe(3);
    expect(widgets[0]?.className).toBe("widget widget--value gx-1 gw-3");
    // without a stylesheet nothing has a height: the arranged rows, in fine rows of 8 px
    expect((widgets[2] as HTMLElement).style.getPropertyValue("--y")).toBe(String(3 * 11 + 1));
    expect((widgets[2] as HTMLElement).style.getPropertyValue("--h")).toBe(String(4 * 11));
    expect((document.querySelector(".home-grid") as HTMLElement).style.getPropertyValue("--rows")).toBe(String(7 * 11));
  });

  it("shows a value with the server's words and draws its curve", async () => {
    page();
    const link = await screen.findByRole("link", { name: /Schlafdauer: 7-Tage-Mittel 7 h 12 min/ });
    expect(link.getAttribute("href")).toBe("/values/loinc:93832-4/");
    expect(screen.getByText("7 h 12 min")).toBeTruthy();
    expect(screen.getByText("in deinem üblichen Bereich, aber unter der Empfehlung").className).toContain(
      "w-rating--good",
    );
    expect(screen.getByText("Letzte Nacht: 6 h 50 min")).toBeTruthy();
    expect(screen.getByText(/90 Tage/).textContent).toBe("90 Tage · üblich 6:29–7:08 h");
    expect(link.querySelector("path.spark-line")).toBeTruthy();
    expect(link.querySelector("rect.spark-band")).toBeTruthy();
    expect(screen.getByText("Kein Wert gewählt oder noch keine Daten.")).toBeTruthy();
  });

  it("addresses a formal account with Sie", async () => {
    setBoot({ formal: true });
    served = { ...start, notices: [{ kind: "tasks", count: 1, href: "/plan/tasks/" }] };
    page();
    expect(await screen.findByText(/für Ihren Plan wartet auf Ihre Antwort/)).toBeTruthy();
  });
});

describe("the small curve", () => {
  const points = toPoints(series);
  it("draws a line through many points and dots for few", () => {
    const many = draw(points, [6.48, 7.13], 240);
    expect(many?.path?.startsWith("M4.0,")).toBe(true);
    expect(many?.dots).toEqual([]);
    expect(many?.band && many.band.height > 0).toBe(true);
    const few = draw(points.slice(0, 3), null, 240);
    expect(few?.path).toBeNull();
    expect(few?.dots.length).toBe(3);
    expect(draw([], null, 240)).toBeNull();
  });
  it("breaks the line after a week without values and finds the nearest day", () => {
    const gap = points.filter((_, i) => i < 8 || i > 20);
    expect((draw(gap, null, 240)?.path?.match(/M/g) ?? []).length).toBe(2);
    const drawing = draw(points, null, 240);
    expect(drawing?.nearest(4)).toEqual(points[0]);
    expect(drawing?.nearest(234)).toEqual(points[29]);
  });
  it("smooths long series with a 7-day mean", () => {
    const long = Array.from({ length: 60 }, (_, i) => ({ t: i * 86400000, v: i % 2 }));
    const mean = rolling(long, 7);
    expect(mean.length).toBe(57); // the first three days have too few days before them
    expect(mean[mean.length - 1]?.v).toBeCloseTo(4 / 7);
  });
});

describe("content that does not fit its widget", () => {
  // a body 100 px high whose content needs ``needs`` px at full size and shrinks with the factor
  function body(needs: number) {
    const element = document.createElement("div");
    Object.defineProperty(element, "clientHeight", { value: 100 });
    Object.defineProperty(element, "scrollHeight", {
      get: () => needs * Number(element.style.getPropertyValue("--fit") || 1),
    });
    return element;
  }
  it("is left alone when it fits", () => {
    const fits = body(100);
    fitBody(fits, false);
    expect(fits.style.getPropertyValue("--fit")).toBe("");
    expect(fits.classList.contains("is-scrolling")).toBe(false);
  });
  it("is scaled down step by step, only as far as needed", () => {
    const tight = body(110);
    fitBody(tight, false);
    expect(tight.style.getPropertyValue("--fit")).toBe("0.9");
    expect(tight.hasAttribute("tabindex")).toBe(false);
  });
  it("is never scaled below 85 %: the rest scrolls, by keyboard too", () => {
    const long = body(200);
    fitBody(long, false);
    expect(long.style.getPropertyValue("--fit")).toBe("0.85");
    expect(long.classList.contains("is-scrolling")).toBe(true);
    expect(long.getAttribute("tabindex")).toBe("0");
  });
  it("is not scaled at all when the person set a larger font in the browser", () => {
    const own = body(110);
    fitBody(own, true);
    expect(own.style.getPropertyValue("--fit")).toBe("");
    expect(own.classList.contains("is-scrolling")).toBe(true);
    fitBody(own, false); // measured again: the earlier marks go first
    expect(own.style.getPropertyValue("--fit")).toBe("0.9");
    expect(own.classList.contains("is-scrolling")).toBe(false);
  });
});

describe("the grid rule", () => {
  const base = [
    { id: "a", x: 0, y: 0, w: 3, h: 2 },
    { id: "b", x: 3, y: 0, w: 3, h: 2 },
    { id: "c", x: 0, y: 2, w: 6, h: 3 },
    { id: "d", x: 6, y: 0, w: 6, h: 2 },
  ];
  it("shows each widget in whole rows: as arranged, never fewer than its content needs, at most one more", () => {
    expect(PER_ROW).toBe(11);
    expect(shownRows(100, 2)).toBe(2); // fits its two rows
    expect(shownRows(300, 2)).toBe(4); // never smaller than the content: whole rows more
    expect(shownRows(100, 8)).toBe(3); // eight rows for 100 px: the row it needs and one more
    expect(shownRows(275, 4)).toBe(4); // two value tiles of 275 and 337 px: both in four rows, equally tall
    expect(shownRows(337, 4)).toBe(4);
    const shown = fitted(base, { a: 100, b: 300, d: 60 }); // c: a chart, no height of its own
    expect(shown.map((w) => [w.id, w.y, w.h])).toEqual([
      ["a", 0, 22], // its own two rows, not those of its neighbour (request, 2026-12-12
      ["b", 0, 44], // its content needs four rows
      ["c", 44, 33], // a chart: its three rows, below b
      ["d", 0, 22],
    ]);
    expect(fitted(base, {}).map((w) => [w.y, w.h])).toEqual(base.map((w) => [w.y * 11, w.h * 11]));
    expect(base[0]?.h).toBe(2); // the arranged layout stays as it is
  });
  it("never lets widgets overlap and keeps gaps the person left (request, 2026-12-13", () => {
    const placed = resolve([
      { id: "a", x: 0, y: 0, w: 6, h: 2 },
      { id: "b", x: 3, y: 1, w: 6, h: 2 },
      { id: "c", x: 0, y: 9, w: 3, h: 1 },
    ]);
    expect(placed.map((w) => [w.id, w.y])).toEqual([
      ["a", 0],
      ["b", 2],
      ["c", 9],
    ]);
  });
  it("closes the room a widget no longer needs, but keeps a gap left on purpose (request, 2026-12-18", () => {
    const page = [
      { id: "advice", x: 0, y: 0, w: 8, h: 8 },
      { id: "below", x: 0, y: 8, w: 8, h: 2 },
      { id: "apart", x: 0, y: 12, w: 8, h: 2 }, // two empty rows above it, left on purpose
      { id: "side", x: 8, y: 0, w: 4, h: 4 },
    ];
    const shown = fitted(page, { advice: 150, below: 100, apart: 100, side: 300 });
    expect(shown.map((w) => [w.id, w.y / PER_ROW, w.h / PER_ROW])).toEqual([
      ["advice", 0, 3], // its text needs 2 rows: shown in 3, not 8
      ["below", 3, 2], // right under it: the room it no longer needs is gone
      ["apart", 7, 2], // the two rows left empty stay
      ["side", 0, 4],
    ]);
    // while arranging, the stored places follow the same way
    expect(flowed(page, { advice: 3 }).map((w) => [w.id, w.y])).toEqual([
      ["advice", 0],
      ["below", 3],
      ["apart", 7],
      ["side", 0],
    ]);
  });
});
