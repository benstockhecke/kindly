import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Trends } from "./api";
import { TrendsPage, trendConfig } from "./TrendsPage";

// Synthetic: one striking trend, one watched trend, two values to choose from.
const page: Trends = {
  tabs: [
    { key: "trends", name: "Trends", href: "/analysis/trends/" },
    { key: "explore", name: "Erkunden", href: "/analysis/explore/" },
  ],
  as_of: "Stand 12.12.2026",
  state: "cards",
  size: 0.5,
  sizes: [
    { value: 0.2, label: "kleine Änderung (0,2 SD)" },
    { value: 0.5, label: "spürbare Änderung (0,5 SD, Standard)" },
  ],
  cards: [{ code: "hrv", name: "HRV", days: 90, text: "In den letzten 90 Tagen höher geworden", watched: false }],
  flat: { summary: "1 Wert ohne klaren Trend", names: "Ruhepuls" },
  mine: [{ code: "pulse", days: 30, name: "Ruhepuls" }],
  can_add: true,
  options: [
    {
      area: "Herz",
      values: [
        { code: "hrv", name: "HRV" },
        { code: "pulse", name: "Ruhepuls" },
      ],
    },
  ],
  periods: [30, 90, 365, 0],
  first_day: "2026-01-01",
};
const chart = {
  config: {},
  data: {
    periods: [],
    charts: {
      c1: {
        series: [{ trend: { words: "Höher geworden", slope: 1.25, change: 3.8, low: 0.5, high: 2, p: 0.0004 } }],
        values: [{ unit: "ms", decimals: 0 }],
      },
    },
  },
};
const calls: { method: string; url: string; body: unknown }[] = [];
const drawn: string[] = [];

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <TrendsPage />
    </QueryClientProvider>,
  );
}
const sent = (path: string) => calls.filter((call) => call.method !== "GET" && call.url.endsWith(path));

beforeEach(() => {
  calls.length = 0;
  drawn.length = 0;
  setBoot({ formal: false, brand: "kindly" });
  // the site's chart library, as far as the page calls it
  vi.stubGlobal("kindlyBoardCharts", {
    draw: () => {},
    line: (holder: HTMLElement) => {
      drawn.push("line");
      holder.append("chart");
    },
    describe: () => drawn.push("described"),
  });
  vi.stubGlobal("kindlyChart", {
    DAY: 86_400_000,
    today: () => Date.UTC(2026, 11, 12),
    number: (value: number, decimals: number) => value.toFixed(decimals).replace(".", ","),
    amount: (value: number) => String(value),
    unitAfter: (meta: { unit?: string }) => meta.unit ?? "",
    i18n: () => ({ per30: "je 30 Tage", range95: "95-%-Bereich", trendFew: "zu wenige Tage für einen Trend" }),
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      const path = new URL(request.url).pathname;
      const body = text ? JSON.parse(text) : null;
      calls.push({ method: request.method, url: path, body });
      let answer: unknown = page;
      if (path.endsWith("/charts")) answer = chart;
      else if (path.endsWith("/trends") && request.method === "PUT") answer = body;
      else if (path.endsWith("/size")) answer = { saved: true, said: [] };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the trends tab", () => {
  it("asks for each card's chart and says the trend from the chart's own numbers", async () => {
    show();
    const card = (await screen.findByRole("heading", { name: "HRV" })).closest("article") as HTMLElement;
    await waitFor(() =>
      expect(
        within(card).getByText(/Höher geworden in den letzten 90 Tagen: \+1,3 ms je 30 Tage, insgesamt \+4 ms/),
      ).toBeTruthy(),
    );
    expect(within(card).getByText(/95-%-Bereich \+0,5 … \+2,0; p < 0,001/)).toBeTruthy();
    expect(drawn).toContain("line");
    expect(drawn).toContain("described"); // the chart in words, for readers
    const asked = sent("/charts").map(
      (call) => (call.body as { config: { charts: { values: { f: string }[]; ma: number[] }[] } }).config.charts[0],
    );
    expect(asked.map((c) => c?.values[0]?.f).sort()).toEqual(["hrv", "pulse"]);
    expect(screen.getByRole("link", { name: "Trends" }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByText("1 Wert ohne klaren Trend")).toBeTruthy();
  });

  it("changes the period of a card, and keeps it for a watched trend", async () => {
    show();
    const mine = (await screen.findByRole("heading", { name: "Ruhepuls" })).closest("article") as HTMLElement;
    fireEvent.click(within(mine).getByRole("button", { name: "1 J" }));
    await waitFor(() => expect(sent("/trends").length).toBe(1));
    expect(sent("/trends")[0]?.body).toEqual({ items: [{ code: "pulse", days: 365, name: "" }] });
    expect(within(mine).getByRole("button", { name: "1 J" }).getAttribute("aria-pressed")).toBe("true");
    await waitFor(() =>
      expect(sent("/charts").some((call) => JSON.stringify(call.body).includes('"ma":[28]'))).toBe(true),
    );
  });

  it("watches a striking trend, stops watching, adds one, and sets what counts as striking", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Beobachten" }));
    await waitFor(() => expect(sent("/trends").length).toBe(1));
    expect(sent("/trends")[0]?.body).toEqual({
      items: [
        { code: "pulse", days: 30, name: "" },
        { code: "hrv", days: 90, name: "" },
      ],
    });
    fireEvent.click(screen.getByRole("button", { name: "Nicht mehr beobachten: Ruhepuls" }));
    await waitFor(() => expect(sent("/trends").length).toBe(2));
    expect(sent("/trends")[1]?.body).toEqual({ items: [] });
    fireEvent.change(screen.getByLabelText("Wert"), { target: { value: "hrv" } });
    fireEvent.change(screen.getByLabelText("Zeitraum"), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Trend beobachten" }));
    await waitFor(() => expect(sent("/trends").length).toBe(3));
    expect(sent("/trends")[2]?.body).toEqual({
      items: [
        { code: "pulse", days: 30, name: "" },
        { code: "hrv", days: 0, name: "" },
      ],
    });
    fireEvent.click(screen.getByLabelText("kleine Änderung (0,2 SD)"));
    await waitFor(() => expect(sent("/size")[0]?.body).toEqual({ size: 0.2 }));
  });

  it("builds a card's chart: a week's average up to 120 days, four weeks beyond, never before the first day", () => {
    const last = Date.UTC(2026, 11, 12);
    expect(trendConfig("hrv", 90, "2026-01-01", last)).toMatchObject({
      periods: [{ start: "2026-09-14", end: "2026-12-12" }],
      charts: [{ ma: [7], trend: true }],
    });
    expect(trendConfig("hrv", 0, "2026-01-01", last)).toMatchObject({
      periods: [{ start: "2026-01-01", end: "2026-12-12" }],
      charts: [{ ma: [28] }],
    });
    expect(trendConfig("hrv", 365, "2026-06-01", last).periods[0]?.start).toBe("2026-06-01");
  });
});
