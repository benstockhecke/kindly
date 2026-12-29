import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { TileChart, Values, ValueTile } from "./api";
import { draw, inPeriod, median, remark } from "./spark";
import { ValuesPage } from "./ValuesPage";

const DAY = 86400000;
const TODAY = Date.UTC(2026, 11, 11);
const day = (back: number) => new Date(TODAY - back * DAY).toISOString().slice(0, 10);
const chart = (series: [string, number][], more: Partial<TileChart> = {}): TileChart => ({
  unit: "/min",
  decimals: 0,
  duration: null,
  clock: null,
  sparse: false,
  events: false,
  soft: false,
  series,
  ...more,
});
const daily = (count: number, value: (i: number) => number): [string, number][] =>
  Array.from({ length: count }, (_, i) => [day(count - i), value(i)] as [string, number]);

const pulse: ValueTile = {
  code: "loinc:40443-4",
  name: "Ruhepuls (Uhr)",
  short: "Ruhepuls",
  area: "vitals",
  href: "/values/value/loinc:40443-4/",
  value: "56 /min",
  unit: "",
  rated: true,
  tone: "good",
  words: "in deinem üblichen Bereich",
  guideline: null,
  meta: "7-Tage-Mittel",
  mark: { label: "Garmin", icon: null, logo: "/static/sources/logos/garmin.svg", ai: false },
  chart: chart(daily(100, (i) => 54 + (i % 5))),
};
const weight: ValueTile = {
  code: "loinc:29463-7",
  name: "Körpergewicht",
  short: "Gewicht",
  area: "body",
  href: "/values/value/loinc:29463-7/",
  value: "81,4",
  unit: "kg",
  rated: false,
  tone: "neutral",
  words: "",
  guideline: null,
  meta: "08.12.2026",
  mark: { label: "Eigener Eintrag", icon: "pencil", logo: null, ai: true },
  chart: chart(
    [
      [day(3), 81.4],
      [day(40), 82],
    ],
    { unit: "kg", decimals: 1 },
  ),
};
const values: Values = {
  key: [pulse],
  areas: [{ key: "body", name: "Körper", description: "Körper und Gewicht", tiles: [weight] }],
  chips: [
    { key: "vitals", name: "Vitalwerte", description: "Puls, Blutdruck, Atmung" },
    { key: "body", name: "Körper", description: "Körper und Gewicht" },
  ],
  links: {
    month: "/values/month/",
    own: "/values/own/",
    linking: "/values/links/settings/",
    source_order: "/values/source-order/",
    sources: "/sources/",
    entry: "/enter/",
  },
};

let served: Values = values;
function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <ValuesPage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  served = values;
  window.localStorage.clear();
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(TODAY + 10 * 3600 * 1000));
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(served), { headers: { "Content-Type": "application/json" } })),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("My values", () => {
  it("shows each value with the server's rating or a plain line, its chart and where it comes from", async () => {
    show();
    const rated = await screen.findByRole("link", { name: /Ruhepuls/ });
    expect(rated.getAttribute("href")).toBe("/values/value/loinc:40443-4/");
    expect(rated.className).toBe("tile tile--big");
    expect(rated.querySelector(".tile-delta")?.className).toBe("tile-delta tile-rating--good");
    expect(rated.querySelector(".tile-delta")?.textContent).toBe("in deinem üblichen Bereich");
    expect(rated.querySelector("path.spark-line")).toBeTruthy();
    expect(rated.querySelector("line.spark-median")).toBeTruthy();
    expect(rated.querySelector("img.source-mark-logo")?.getAttribute("src")).toBe("/static/sources/logos/garmin.svg");
    const plain = screen.getByRole("link", { name: /Gewicht/ });
    expect(plain.querySelector(".tile-value")?.textContent).toBe("81,4 kg");
    expect(plain.querySelector(".tile-delta")?.textContent).toBe("2 Tage mit Wert"); // 90 days: both entries
    expect(screen.getByRole("button", { name: "Vitalwerte" }).getAttribute("title")).toBe("Puls, Blutdruck, Atmung");
    expect(plain.querySelector(".source-mark")?.getAttribute("title")).toBe("Eigener Eintrag · mit KI");
    expect(plain.querySelectorAll("circle.spark-dot").length).toBe(2); // few values: dots, no line
    expect(screen.getByRole("heading", { level: 2, name: "Körper" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Monatskalender" }).getAttribute("href")).toBe("/values/month/");
  });

  it("the period changes what the charts show and is remembered, nothing else is", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "30 Tage" }));
    expect(screen.getByRole("button", { name: "30 Tage" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("link", { name: /Gewicht/ }).querySelector(".tile-delta")?.textContent).toBe(
      "ein Tag mit Wert",
    );
    expect(window.localStorage.getItem("kindly.period")).toBe("30");
    expect(window.localStorage.length).toBe(1); // no value of the person
  });

  it("narrows by area and by search, and says when nothing matches", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Körper" }));
    expect(screen.queryByRole("link", { name: /Ruhepuls/ })).toBeNull();
    expect(screen.getByRole("link", { name: /Gewicht/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Alle" }));
    fireEvent.change(screen.getByRole("searchbox", { name: "Wert suchen" }), { target: { value: "ruhe" } });
    expect(screen.getByRole("link", { name: /Ruhepuls/ })).toBeTruthy();
    expect(screen.queryByRole("link", { name: /Gewicht/ })).toBeNull();
    fireEvent.change(screen.getByRole("searchbox", { name: "Wert suchen" }), { target: { value: "xyz" } });
    expect(screen.getByText("Kein Wert passt.")).toBeTruthy();
  });

  it("gives a value the server has a number but no words for a plain line from the period", async () => {
    served = { ...values, key: [{ ...pulse, words: "", chart: chart([[day(1), 56]]) }] };
    show();
    const tile = await screen.findByRole("link", { name: /Ruhepuls/ });
    expect(tile.querySelector(".tile-delta")?.textContent).toBe("ein Tag mit Wert");
  });

  it("without values: where to begin, and an example marked as one", async () => {
    setBoot({ formal: true });
    served = { ...values, key: [], areas: [], chips: [] };
    show();
    expect(await screen.findByText(/Noch keine Werte\. Tragen Sie zum Beispiel/)).toBeTruthy();
    expect(screen.getByRole("figure", { name: "Beispiel, nicht Ihre Werte" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Datenquelle verbinden" }).getAttribute("href")).toBe("/sources/");
    expect(screen.queryByRole("searchbox")).toBeNull();
  });
});

describe("the small chart of a tile", () => {
  it("takes the days of the period and draws a 7-day mean over longer periods", () => {
    const year = chart(daily(200, (i) => i % 7));
    expect(inPeriod(year, 30, TODAY).length).toBe(29); // the last 30 days, today among them
    const month = draw(year, inPeriod(year, 30, TODAY), 30, TODAY);
    const quarter = draw(year, inPeriod(year, 90, TODAY), 90, TODAY);
    expect((month?.path?.match(/L/g) ?? []).length).toBe(28); // every day
    expect((quarter?.path?.match(/L/g) ?? []).length).toBe(85); // the mean needs four days before it
    expect(month?.median).toBe(3);
    expect(draw(year, [], 30, TODAY)).toBeNull();
  });
  it("draws laboratory values and events as dots", () => {
    const lab = chart(
      daily(20, (i) => 5 + i),
      { sparse: true },
    );
    expect(draw(lab, inPeriod(lab, 365, TODAY), 365, TODAY)?.path).not.toContain("NaN");
    const events = chart(
      daily(10, (i) => (i % 2 ? 2 : 0)),
      { events: true },
    );
    const drawn = draw(events, inPeriod(events, 30, TODAY), 30, TODAY);
    expect(drawn?.path).toBeNull();
    expect(drawn?.dots.length).toBe(5); // only the days it happened
  });
  it("says a plain thing under the number, in softer words for own ratings", () => {
    expect(remark(chart([]), [])).toEqual({ kind: "none" });
    const events = chart(
      daily(10, (i) => (i % 2 ? 2 : 0)),
      { events: true },
    );
    expect(remark(events, inPeriod(events, 30, TODAY))).toEqual({ kind: "events", on: 5, of: 10 });
    const mood = chart(
      daily(10, (i) => (i === 9 ? 90 : 50)),
      { soft: true },
    );
    expect(remark(mood, inPeriod(mood, 30, TODAY))).toEqual({ kind: "higher" });
    const steady = chart(
      daily(10, () => 50),
      { soft: true },
    );
    expect(remark(steady, inPeriod(steady, 30, TODAY))).toEqual({ kind: "usual" });
    expect(remark(chart(daily(10, (i) => i)), inPeriod(chart(daily(10, (i) => i)), 30, TODAY))).toEqual({
      kind: "nothing",
    });
    expect(median([3, 1, 2, 10])).toBe(2.5);
  });
});
