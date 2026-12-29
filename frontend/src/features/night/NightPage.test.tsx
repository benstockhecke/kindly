import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Night } from "./api";
import { rowsOf } from "./NightChart";
import { nightRoute } from "./route";

// A synthetic night: 23:00 to 06:00 Berlin time, mask and sleep, three events, leak and pulse of both sources.
const START = Date.UTC(2026, 11, 9, 22, 0, 0) / 1000;
const iso = (seconds: number) => new Date(seconds * 1000).toISOString();
const night: Night = {
  day: "2026-12-10",
  time_zone: "Europe/Berlin",
  empty: false,
  start: iso(START),
  end: iso(START + 8 * 3600),
  spans: [
    { key: "sleep", source: "watch", intervals: [{ start: iso(START + 600), end: iso(START + 7 * 3600) }] },
    { key: "mask", source: "device", intervals: [{ start: iso(START + 900), end: iso(START + 7 * 3600) }] },
  ],
  events: [
    { at: iso(START + 3600), kind: "obstructive", type: "Obstructive Apnea", seconds: 12 },
    { at: iso(START + 7200), kind: "hypopnea", type: "Hypopnea", seconds: 10 },
    { at: iso(START + 9000), kind: "obstructive", type: "Obstructive Apnea", seconds: 14 },
  ],
  events_recorded: true,
  series: [
    {
      key: "leak",
      unit: "L/min",
      source: "device",
      reach: 150,
      gap: 300,
      points: [
        [START + 3600, 4.2],
        [START + 3660, 30],
      ],
    },
    { key: "pulse", unit: "/min", source: "device", reach: 150, gap: 300, points: [[START + 3600, 60.4]] },
    { key: "pulse", unit: "/min", source: "watch", reach: 150, gap: 300, points: [[START + 3600, 59]] },
  ],
  phases: { deep: 90, light: 230, rem: 85, awake: 15 },
  figures: { mask_minutes: 428, sleep_minutes: 460, events: 3, large_leak_minutes: 1, lowest_spo2: null },
};

function page(day: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([nightRoute(root)]),
    history: createMemoryHistory({ initialEntries: [`/values/nights/${day}/`] }),
    trailingSlash: "always",
  });
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

function answer(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("the night's page", () => {
  const asked: string[] = [];
  beforeEach(() => {
    asked.length = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: Request | string) => {
        const url = typeof input === "string" ? input : input.url;
        asked.push(url);
        const day = url.match(/nights\/(\d{4}-\d{2}-\d{2})/)?.[1] ?? "";
        return answer(
          day === "2026-12-10"
            ? night
            : {
                ...night,
                day,
                empty: true,
                start: null,
                end: null,
                spans: [],
                events: [],
                series: [],
                figures: null,
                phases: null,
              },
        );
      }),
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows the figures, the rows by name and the table, in the person's time zone", async () => {
    page("2026-12-10");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Die Nacht vor Donnerstag, 10. Dezember 2026" }),
    ).toBeTruthy();
    expect(await screen.findByText("7:08")).toBeTruthy(); // 428 minutes with the mask
    expect(screen.getByText("Obstruktiv")).toBeTruthy();
    expect(screen.getByText("Zentral")).toBeTruthy(); // a kind without events still has its row, with 0
    expect(screen.queryByText("Andere Ereignisse")).toBeNull();
    expect(screen.getAllByText("Leckage").length).toBeGreaterThan(0);
    expect(screen.getByText(/23:10–06:00/)).toBeTruthy(); // the sleep bar's times, Berlin
    expect(document.title).toBe("Die Nacht vor Donnerstag, 10. Dezember 2026 · kindly");
  });

  it("puts the device and the watch into one row when the unit is the same", () => {
    const rows = rowsOf(night);
    expect(rows.map((row) => row.key)).toEqual(["leak", "pulse"]);
    expect(rows[1]?.series.map((s) => s.source)).toEqual(["device", "watch"]);
    expect(rows[0]?.scale.low).toBe(0); // leak starts at zero
  });

  it("fetches the neighbours ahead and pages without leaving the page", async () => {
    page("2026-12-10");
    await screen.findByText("7:08");
    await waitFor(() => expect(asked.some((url) => url.includes("2026-12-09"))).toBe(true));
    fireEvent.click(screen.getByRole("link", { name: /Mi\.? 9\.12\./ }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Die Nacht vor Mittwoch, 9. Dezember 2026" }),
    ).toBeTruthy();
    expect(await screen.findByText(/keine Werte des CPAP-Geräts/)).toBeTruthy();
  });

  it("reads every value at one time with the arrow keys", async () => {
    const { container } = page("2026-12-10");
    await screen.findByText("7:08");
    const rows = container.querySelector(".night-rows") as HTMLElement;
    const plot = container.querySelector(".night-axis") as HTMLElement;
    plot.getBoundingClientRect = () => ({
      left: 100,
      right: 900,
      width: 800,
      top: 0,
      bottom: 20,
      height: 20,
      x: 100,
      y: 0,
      toJSON: () => ({}),
    });
    rows.getBoundingClientRect = () => ({
      left: 0,
      right: 1000,
      width: 1000,
      top: 0,
      bottom: 400,
      height: 400,
      x: 0,
      y: 0,
      toJSON: () => ({}),
    });
    for (let i = 0; i < 12; i++) fireEvent.keyDown(rows, { key: "ArrowRight" }); // 12 x 5 minutes: 00:00
    const tip = container.querySelector(".night-tip") as HTMLElement;
    expect(tip.textContent).toContain("00:00");
    expect(tip.textContent).toContain("4,2 L/min");
    expect(tip.textContent).toContain("60,4 /min");
    expect(tip.textContent).toContain("59 /min");
    expect(tip.textContent).toContain("Obstruktiv");
  });

  it("addresses the person formally when the account chose so", async () => {
    setBoot({ formal: true });
    page("2026-12-10");
    expect(await screen.findByText(/Fahren Sie mit dem Zeiger/)).toBeTruthy();
  });

  it("refuses an address that is no day", async () => {
    page("heute");
    await waitFor(() => expect(asked).toEqual([]));
    expect(screen.queryByText("Auf einer Zeitachse")).toBeNull();
  });
});
