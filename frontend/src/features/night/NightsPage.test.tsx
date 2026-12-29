import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { NightList, NightRow } from "./api";
import { nightRoute, nightsRoute } from "./route";

// Synthetic: one night recorded by the watch (record 1) and the CPAP (record 2), and a piece of the evening before.
const linked: NightRow = {
  day: "2026-12-10",
  main: true,
  records: [1, 2],
  parts: [
    {
      source: "Garmin",
      intervals: [{ start: "2026-12-09T22:00:00Z", end: "2026-12-10T05:00:00Z" }],
      minutes: 420,
      values: [{ name: "Schlaf", value: 7, unit: "h", decimals: 1, duration: 60, clock: null }],
    },
    {
      source: "ResMed",
      intervals: [{ start: "2026-12-09T22:10:00Z", end: "2026-12-10T04:50:00Z" }],
      minutes: 400,
      values: [{ name: "AHI", value: 3.24, unit: "/h", decimals: 1, duration: null, clock: null }],
    },
  ],
  members: [
    { record: 1, source: "Garmin", start: "2026-12-09T22:00:00Z", end: "2026-12-10T05:00:00Z" },
    { record: 2, source: "ResMed", start: "2026-12-09T22:10:00Z", end: "2026-12-10T04:50:00Z" },
  ],
  join_with: { records: [3], day: "2026-12-09", start: "2026-12-09T19:00:00Z", end: "2026-12-09T20:30:00Z" },
};
const piece: NightRow = {
  day: "2026-12-09",
  main: false,
  records: [3],
  parts: [
    {
      source: "Garmin",
      intervals: [{ start: "2026-12-09T19:00:00Z", end: "2026-12-09T20:30:00Z" }],
      minutes: 90,
      values: [],
    },
  ],
  members: [{ record: 3, source: "Garmin", start: "2026-12-09T19:00:00Z", end: "2026-12-09T20:30:00Z" }],
  join_with: null,
};
const list: NightList = {
  days: 120,
  method: { name: "Zeitfenster", version: 2 },
  has_cpap: true,
  total: 20,
  nights: [linked, piece],
};

function page() {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([nightsRoute(root), nightRoute(root)]),
    history: createMemoryHistory({ initialEntries: ["/values/nights/"] }),
    trailingSlash: "always",
  });
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queries}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

function answer(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("the list of nights", () => {
  const calls: { method: string; url: string; body: unknown; csrf: string | null }[] = [];
  let fail = false;
  beforeEach(() => {
    calls.length = 0;
    fail = false;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        const body = request.method === "POST" ? await request.clone().json() : null;
        calls.push({ method: request.method, url: request.url, body, csrf: request.headers.get("X-CSRFToken") });
        if (request.method === "POST") return fail ? answer({ detail: "no" }, 404) : answer({ done: true });
        return answer(list);
      }),
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows a line per night and source, in the person's time zone and number format", async () => {
    page();
    expect(await screen.findByRole("heading", { level: 1, name: "Nächte" })).toBeTruthy();
    expect(await screen.findByText("23:00–06:00")).toBeTruthy(); // Berlin
    expect(screen.getByText("7 h")).toBeTruthy(); // 420 minutes
    expect(screen.getByText("AHI 3,2 /h")).toBeTruthy();
    expect(screen.getByText("Schlaf 7 h")).toBeTruthy();
    expect(screen.getByText("Nickerchen")).toBeTruthy();
    expect(screen.getByText(/Maskenzeiten des CPAP-Geräts/)).toBeTruthy();
    expect(screen.getByText(/Verfahren „Zeitfenster“ \(Version 2\)/)).toBeTruthy();
    expect(document.title).toBe("Nächte · kindly");
    expect(document.querySelectorAll("tbody.night").length).toBe(2);
    const drawn = document.querySelector("tbody.night rect");
    expect(drawn?.getAttribute("x")).toBe("300"); // 23:00 is 300 minutes after 18:00
    expect(drawn?.getAttribute("width")).toBe("420");
  });

  it("addresses a formal account with Sie", async () => {
    setBoot({ formal: true });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => answer({ ...list, has_cpap: false })),
    );
    page();
    expect(await screen.findByText(/die Ihre Datenquellen aufgezeichnet haben/)).toBeTruthy();
  });

  it("joins a night with the entry before and says so", async () => {
    page();
    fireEvent.click(
      await screen.findByRole("button", { name: /Mit dem Eintrag davor als eins zählen \(09.12.2026, 20:00–21:30\)/ }),
    );
    expect(await screen.findByText(/Wird ab jetzt als eins gezeigt/)).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.url).toContain("/api/v1/health/nights/join");
    expect(post?.body).toEqual({ groups: [[1, 2], [3]] });
    expect(post?.csrf).toBe("test-csrf");
    await waitFor(() => expect(calls.filter((call) => call.method === "GET").length).toBe(2)); // the list is asked again
  });

  it("takes a recording out of its night", async () => {
    page();
    fireEvent.click(await screen.findByRole("button", { name: "Herausnehmen: ResMed 23:10–05:50" }));
    expect(await screen.findByText("Die Aufzeichnung wird ab jetzt für sich gezeigt.")).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.url).toContain("/api/v1/health/nights/separate");
    expect(post?.body).toEqual({ record: 2, members: [1, 2] });
  });

  it("says when a change was not saved", async () => {
    fail = true;
    page();
    fireEvent.click(await screen.findByRole("button", { name: "Herausnehmen: ResMed 23:10–05:50" }));
    expect((await screen.findByRole("alert")).textContent).toContain("nicht gespeichert");
  });

  it("asks for more nights on request and leads to a night without loading a page", async () => {
    const router = page();
    fireEvent.click(await screen.findByRole("button", { name: "Weitere Nächte anzeigen" }));
    await waitFor(() => expect(calls.some((call) => call.url.includes("limit=32"))).toBe(true));
    fireEvent.click(screen.getAllByRole("link", { name: /10\.12\./ })[0] as HTMLElement);
    await waitFor(() => expect(router.state.location.pathname).toBe("/values/nights/2026-12-10/"));
  });
});
