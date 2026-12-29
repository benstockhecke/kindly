import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Overview, Recipe, Run } from "./api";
import { analysisRoutes } from "./route";

// Synthetic: an overview with one connection, one pattern, one trend, a suggestion and a method; a recipe; a result.
const overview: Overview = {
  tabs: [
    { key: "trends", name: "Trends", href: "/analysis/trends/" },
    { key: "7", name: "Schlaf", href: "/analysis/tab/7/" },
  ],
  recovery: {
    courses: "/analysis/run/3/",
    together: "",
    items: [{ name: "HRV", text: "im üblichen Bereich", attention: false, fresh: false }],
    sleep: { text: "Index 82 von 100, aus 40 Tagespaaren.", href: "/analysis/run/4/" },
  },
  advice: [
    {
      key: "regular",
      title: "Regelmäßige Schlafzeiten",
      text: "Jeden Tag etwa zur selben Zeit.",
      more: "Mehr dazu.",
      evidence: "Konsenserklärung",
      condition: "dein Schlaf unregelmäßig war",
      rests: "solange du krank bist",
      sources: [{ label: "Synthetic et al. 2024", url: "https://example.org/study" }],
    },
  ],
  advice_notes: [],
  as_of: "Stand 12.12.2026 · deine Daten von 01.06.2026 bis 11.12.2026",
  state: "cards",
  connections: [
    {
      card: '<p class="card-text">Wenn <strong>Schritte</strong> höher als sonst waren, war <strong>Schlaf</strong> öfter länger.</p>',
      x: "steps",
      y: "sleep",
      lag: 1,
    },
  ],
  all_found: { label: "Alle 3 Zusammenhänge ansehen", href: "/analysis/run/9/" },
  timing: [{ kind: "weekday", text: "Schritte: am meisten am Samstag", note: "über 20 Wochen" }],
  patterns: [
    {
      card: '<p class="card-text"><strong>Ruhepuls</strong>: niedriger seit Oktober</p>',
      explore: "/analysis/explore/?pattern=pulse",
    },
  ],
  trends: ['<article class="card trend-card"><p class="card-text"><strong>Gewicht</strong>: fällt</p></article>'],
  recipes: [
    {
      key: "association",
      name: "Zusammenhang zweier Werte",
      description: "Wie zwei Werte zusammen gehen.",
      method: "Rangkorrelation.",
      sources: [],
      today: "",
      daily: false,
      start: "/analysis/new/association/",
    },
  ],
  runs: [
    { started: "12.12.2026 08:00", name: "Zusammenhang zweier Werte", status: "Fertig", href: "/analysis/run/11/" },
  ],
  links: {
    advice: "/analysis/advice/",
    energy: "/analysis/energy/",
    trends: "/analysis/trends/",
    enter: "/enter/",
    sources: "/sources/",
  },
};
const recipe: Recipe = {
  key: "association",
  name: "Zusammenhang zweier Werte",
  description: "Wie zwei Werte zusammen gehen.",
  method: "Rangkorrelation.",
  sources: [{ label: "Synthetic 2020", url: "https://example.org/method" }],
  fields: [
    { name: "x", label: "Merkmal X", feature: true, help: "", value: "" },
    { name: "days", label: "Zeitraum", feature: false, help: "0 = alles", value: "0" },
  ],
  features: [{ code: "steps", name: "Schritte" }],
};
const pending: Run = {
  title: "Zusammenhang zweier Werte",
  meta: "In Arbeit",
  pending: true,
  before: "<p>kindly arbeitet daran.</p>",
  charts: [],
  after: "",
  about: "<ul><li>Merkmal X: Schritte</li></ul>",
};
const done: Run = {
  ...pending,
  meta: "Deine Daten von 01.06.2026 bis 11.12.2026 · Fertig",
  pending: false,
  before: '<p class="lead">Wie Schlaf mit Schritten ging</p>',
  after: '<p class="note">Bereinigt um Trend und Wochentag.</p>',
};
const calls: { method: string; url: string; body: unknown }[] = [];
let run: Run = done;
let ordered = { href: "/analysis/run/12/", errors: [] as string[] };
const assign = vi.fn();

function show(path: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren(analysisRoutes(root)),
    history: createMemoryHistory({ initialEntries: [path] }),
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
const sent = () => calls.filter((call) => call.method !== "GET");

beforeEach(() => {
  calls.length = 0;
  run = done;
  ordered = { href: "/analysis/run/12/", errors: [] };
  assign.mockClear();
  setBoot({ formal: false, brand: "kindly", frame: "analysis" }); // the shell these pages come in
  vi.stubGlobal("location", { ...window.location, origin: window.location.origin, assign });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      const path = new URL(request.url).pathname;
      calls.push({ method: request.method, url: path, body: text ? JSON.parse(text) : null });
      let answer: unknown = overview;
      if (path.endsWith("/tabs/finding")) answer = { href: "/analysis/tab/8/", said: [] };
      else if (path.endsWith("/tabs")) answer = { href: "", said: [] };
      else if (path.includes("/recipes/")) answer = request.method === "GET" ? recipe : ordered;
      else if (path.includes("/runs/")) answer = request.method === "GET" ? run : { saved: true, said: [] };
      else if (path.endsWith("/advice")) answer = overview.advice;
      else if (path.endsWith("/energy")) answer = { document: "<h2>So liest du es</h2>", has_tab: false };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the analyses", () => {
  it("show what was found in the server's words, each with its way on", async () => {
    show("/analysis/");
    expect(await screen.findByRole("heading", { name: "Deine Zusammenhänge" })).toBeTruthy();
    expect(screen.getByText("Schritte", { selector: ".card-server strong" })).toBeTruthy(); // the server's HTML
    expect(screen.getByText(/keine aktuellen Werte/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Schlaf" }).getAttribute("href")).toBe("/analysis/tab/7/");
    expect(screen.getByRole("link", { name: "Dieses Muster erkunden" }).getAttribute("href")).toBe(
      "/analysis/explore/?pattern=pulse",
    );
    expect(screen.getByText("Gewicht", { selector: ".trend-card strong" })).toBeTruthy();
    expect(screen.getByText("Selbst gestartet (1)")).toBeTruthy();
    expect(screen.getByText(/kindly zeigt das, wenn/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Als Diagramm hinzufügen" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/analysis/tab/8/"));
    expect(sent()[0]?.body).toEqual({ x: "steps", y: "sleep", lag: 1 });
    fireEvent.click(screen.getByRole("button", { name: "Neuer Tab" })); // at the limit: no address comes back
    expect(await screen.findByText("Das hat nicht geklappt. Bitte noch einmal versuchen.")).toBeTruthy();
  });

  it("says so when there is nothing yet, and where to begin", async () => {
    const empty: Overview = {
      ...overview,
      state: "empty",
      connections: [],
      all_found: null,
      recovery: null,
      advice: [],
      advice_notes: ["Du hast eingetragen, dass du krank bist. Empfehlungen ruhen."],
      patterns: [],
      trends: [],
      timing: [],
      runs: [],
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(empty), { headers: { "Content-Type": "application/json" } })),
    );
    setBoot({ formal: true, brand: "kindly" });
    show("/analysis/");
    expect(await screen.findByText(/von Ihnen eingetragen oder aus einer Datenquelle/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Wert eintragen" }).getAttribute("href")).toBe("/enter/");
    expect(screen.queryByRole("heading", { name: "Zeitliche Muster" })).toBeNull();
  });

  it("orders an analysis with own choices and goes to its result", async () => {
    const router = show("/analysis/new/association/");
    fireEvent.change(await screen.findByLabelText("Merkmal X"), { target: { value: "steps" } });
    // the method folded away in normal-sized text, instead of small grey print (DR-17)
    expect(screen.getByText("Wie das gerechnet wird").closest("details")?.className).toBe("method-note");
    fireEvent.change(screen.getByLabelText("Zeitraum"), { target: { value: "90" } });
    ordered = { href: "", errors: ["„Merkmal Y“ fehlt."] };
    fireEvent.click(screen.getByRole("button", { name: "Analyse starten" }));
    expect(await screen.findByText("„Merkmal Y“ fehlt.")).toBeTruthy();
    expect(sent()[0]?.body).toEqual({ values: { x: "steps", days: "90" } });
    ordered = { href: "/analysis/run/12/", errors: [] };
    fireEvent.click(screen.getByRole("button", { name: "Analyse starten" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/analysis/run/12/"));
    expect(await screen.findByText("Wie Schlaf mit Schritten ging")).toBeTruthy();
  });

  it("shows a result, deletes it and goes back to the overview", async () => {
    const router = show("/analysis/run/11/");
    expect(await screen.findByText("Bereinigt um Trend und Wochentag.")).toBeTruthy();
    expect(screen.getByText("Deine Daten von 01.06.2026 bis 11.12.2026 · Fertig")).toBeTruthy();
    expect(screen.getByText("Merkmal X: Schritte")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Analyse löschen" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/analysis/"));
    expect(sent()[0]).toMatchObject({ method: "DELETE", url: "/api/v1/analysis/runs/11" });
  });

  it("follows a link to another analysis page inside the app, and lists all suggestions", async () => {
    const router = show("/analysis/energy/");
    expect(await screen.findByRole("heading", { name: "So liest du es" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Energie und Gewicht“ in der Arbeitsfläche anlegen/ })).toBeTruthy();
    fireEvent.click(screen.getByRole("link", { name: "← Analysen" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/analysis/"));
    fireEvent.click(await screen.findByRole("link", { name: "Was helfen kann" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/analysis/advice/"));
    expect(await screen.findByRole("heading", { name: "Regelmäßige Schlafzeiten" })).toBeTruthy();
    expect(screen.queryByText("Jeden Tag etwa zur selben Zeit.")).toBeNull(); // the list: titles, the rest folded
  });

  it("asks again while an analysis is being worked on", async () => {
    run = pending;
    vi.useFakeTimers({ shouldAdvanceTime: true });
    show("/analysis/run/11/");
    expect(await screen.findByText("kindly arbeitet daran.")).toBeTruthy();
    run = done;
    await vi.advanceTimersByTimeAsync(5100);
    expect(await screen.findByText("Bereinigt um Trend und Wochentag.")).toBeTruthy();
    vi.useRealTimers();
  });
});
