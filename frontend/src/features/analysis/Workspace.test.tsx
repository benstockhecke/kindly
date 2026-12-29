import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Board, Explore } from "./api";
import { BoardPage } from "./BoardPage";
import { ExplorePage } from "./ExplorePage";

// Synthetic: a tab with one period and one chart; exploring with three values and one named period.
const options: Board["options"] = {
  values: [
    { code: "pulse", name: "Ruhepuls", about: "Puls in Ruhe", area: "Herz" },
    { code: "hrv", name: "HRV", about: "", area: "Herz" },
    { code: "steps", name: "Schritte", about: "", area: "Bewegung" },
  ],
  types: { line: "Verlauf", scatter: "X gegen Y", table: "Tabelle" },
  transforms: { none: "Tageswert", avg: "Mittel" },
  marks: { line: "Linie", bar: "Balken" },
  scales: { own: "eigene Skalen", common: "gemeinsame Skala" },
  filters: { all: "alle Tage", training: "Trainingstage" },
  groups: { period: "Zeitraum", month: "Monat" },
  resolutions: { day: "Tag", week: "Woche" },
  ma_windows: [7, 28, 90],
  presets: { "30": "Letzte 30 Tage", "90": "Letzte 90 Tage" },
  limits: { charts: 12, values: 4, periods: 4 },
};
const tabs = [
  { key: "trends", name: "Trends", href: "/analysis/trends/" },
  { key: "explore", name: "Erkunden", href: "/analysis/explore/" },
  { key: "7", name: "Schlaf", href: "/analysis/tab/7/" },
];
const board: Board = {
  tabs,
  id: 7,
  name: "Schlaf",
  config: {
    periods: [{ preset: "90" }],
    charts: [{ id: "c1", type: "line", title: "", values: [{ f: "pulse", t: "none" }], filter: "all", width: 2 }],
  },
  options,
  named: [{ key: "p1", id: 1, name: "Urlaub", start: "2026-08-01", end: "2026-08-20", own: true }],
};
const explore: Explore = { tabs, options, max_window: 28, first_day: "2026-01-01", named: board.named };
const computed = (ids: string[]) => ({
  periods: [{ label: "Letzte 90 Tage", start: "2026-09-14", end: "2026-12-12" }],
  charts: Object.fromEntries(
    ids.map((id) => [
      id,
      { type: id === "c2" ? "table" : "line", filter: "alle Tage", values: [{ name: "Ruhepuls" }] },
    ]),
  ),
});
const calls: { method: string; url: string; body: unknown }[] = [];
const drawn: string[] = [];
const assign = vi.fn();

function show(page: React.ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{page}</QueryClientProvider>);
}
const sent = (path: string, method = "") =>
  calls.filter((call) => call.url.endsWith(path) && (method ? call.method === method : call.method !== "GET"));
const settings = (call: { body: unknown } | undefined) => {
  const body = (call?.body ?? { config: { periods: [], charts: [] } }) as {
    config: { periods: unknown[]; charts: Record<string, unknown>[] };
  };
  return body.config;
};

beforeEach(() => {
  calls.length = 0;
  drawn.length = 0;
  assign.mockClear();
  window.localStorage.clear();
  setBoot({ formal: false, brand: "kindly" });
  vi.stubGlobal("location", { ...window.location, assign });
  const note = (kind: string) => (holder: HTMLElement) => {
    drawn.push(kind);
    holder.append(kind);
  };
  vi.stubGlobal("kindlyBoardCharts", {
    draw: note("draw"),
    line: note("line"),
    scatter: note("scatter"),
    pattern: note("pattern"),
    table: note("table"),
    describe: () => {},
    csv: () => drawn.push("csv"),
  });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      const path = new URL(request.url).pathname;
      const body = text ? JSON.parse(text) : null;
      calls.push({ method: request.method, url: path, body });
      let answer: unknown = board;
      const ids = (config: { charts: { id: string }[] }) => config.charts.map((chart) => chart.id);
      if (path.endsWith("/tabs/7/charts")) answer = computed(["c1"]);
      else if (path.endsWith("/tabs/7") && request.method === "PUT")
        answer = { config: body.config, data: computed(ids(body.config)) };
      else if (path.endsWith("/tabs/7") && request.method !== "GET") answer = { saved: true, said: [] };
      else if (path.endsWith("/explore")) answer = explore;
      else if (path.endsWith("/charts")) answer = { config: body.config, data: computed(ids(body.config)) };
      else if (path.endsWith("/explore/tab")) answer = { href: "/analysis/tab/9/", error: "" };
      else if (path.endsWith("/periods"))
        answer = {
          named: [...board.named, { key: "p2", id: 2, name: body.name, start: body.start, end: body.end, own: true }],
          error: "",
        };
      else if (path.includes("/periods/")) answer = { named: [], error: "" };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("a tab of the workspace", () => {
  it("draws its charts and stores every change at once", async () => {
    show(<BoardPage pk={7} />);
    const card = (await screen.findByRole("heading", { name: "Ruhepuls" })).closest("article") as HTMLElement;
    await waitFor(() => expect(drawn).toContain("draw"));
    expect(card.className).toContain("board-card--w2");
    expect(screen.getByRole("link", { name: "Schlaf" }).getAttribute("aria-current")).toBe("page");
    fireEvent.click(within(card).getByRole("button", { name: "Als CSV herunterladen: Ruhepuls" }));
    expect(drawn).toContain("csv");
    // a second chart: X against Y, one day later
    fireEvent.click(screen.getByRole("button", { name: "+ Diagramm" }));
    const editor = screen.getByRole("dialog", { name: "Neues Diagramm" });
    fireEvent.click(within(editor).getByLabelText("X gegen Y"));
    fireEvent.change(within(editor).getByLabelText("X-Achse"), { target: { value: "steps" } });
    fireEvent.change(within(editor).getByLabelText("Y"), { target: { value: "hrv" } });
    fireEvent.change(within(editor).getByLabelText("Y gemessen"), { target: { value: "1" } });
    fireEvent.click(within(editor).getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent("/tabs/7", "PUT").length).toBe(1));
    expect(settings(sent("/tabs/7", "PUT")[0]).charts[1]).toMatchObject({
      id: "c2",
      type: "scatter",
      x: { f: "steps", t: "none" },
      values: [{ f: "hrv", t: "none" }],
      lag: 1,
    });
    expect(await screen.findByRole("heading", { name: "HRV ↔ Schritte" })).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull();
    // move it to the front, then delete the first one in the editor
    fireEvent.click(screen.getByRole("button", { name: "Nach vorn verschieben: HRV ↔ Schritte" }));
    await waitFor(() => expect(sent("/tabs/7", "PUT").length).toBe(2));
    expect(settings(sent("/tabs/7", "PUT")[1]).charts.map((chart) => chart.id)).toEqual(["c2", "c1"]);
    fireEvent.click(screen.getByRole("button", { name: "Diagramm bearbeiten: Ruhepuls" }));
    fireEvent.click(
      within(screen.getByRole("dialog", { name: "Diagramm bearbeiten" })).getByRole("button", {
        name: "Diagramm löschen",
      }),
    );
    await waitFor(() => expect(sent("/tabs/7", "PUT").length).toBe(3));
    expect(settings(sent("/tabs/7", "PUT")[2]).charts.map((chart) => chart.id)).toEqual(["c2"]);
  });

  it("adds a named period next to the first, and renames or deletes the tab", async () => {
    show(<BoardPage pk={7} />);
    fireEvent.click(await screen.findByRole("button", { name: "+ Zeitraum" }));
    const editor = screen.getByRole("dialog", { name: "Zeitraum" });
    expect((within(editor).getByLabelText("Von") as HTMLInputElement).disabled).toBe(true); // own dates only with "own period"
    fireEvent.click(within(editor).getByLabelText("Urlaub"));
    fireEvent.click(within(editor).getByRole("button", { name: "Übernehmen" }));
    await waitFor(() => expect(sent("/tabs/7", "PUT").length).toBe(1));
    expect(settings(sent("/tabs/7", "PUT")[0]).periods).toEqual([
      { preset: "90" },
      { start: "2026-08-01", end: "2026-08-20", name: "Urlaub" },
    ]);
    fireEvent.change(screen.getByLabelText("Name des Tabs"), { target: { value: "Nächte" } });
    fireEvent.click(screen.getByRole("button", { name: "Umbenennen" }));
    await waitFor(() => expect(sent("/tabs/7", "PATCH")[0]?.body).toEqual({ name: "Nächte" }));
    fireEvent.click(screen.getByRole("button", { name: "Tab löschen" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/analysis/"));
    expect(sent("/tabs/7", "DELETE").length).toBe(1);
  });
});

describe("exploring", () => {
  it("asks for what is ticked, keeps the choices in the browser, and saves the view as a tab", async () => {
    show(<ExplorePage asked={{}} onStarted={() => {}} />);
    expect(await screen.findByText("1 von 4 gewählt")).toBeTruthy();
    await waitFor(() => expect(sent("/charts").length).toBe(1));
    expect(settings(sent("/charts")[0]).charts.map((chart) => chart.type)).toEqual(["line", "table"]);
    await waitFor(() => expect(drawn).toEqual(expect.arrayContaining(["line", "table"])));
    expect(screen.getByRole("heading", { name: "Ruhepuls", level: 2 })).toBeTruthy();
    expect(screen.getByLabelText("Ruhepuls").closest("label")?.getAttribute("title")).toBe("Puls in Ruhe");
    fireEvent.click(screen.getByLabelText("Schritte"));
    fireEvent.click(screen.getByLabelText("X gegen Y"));
    await waitFor(() =>
      expect(settings(sent("/charts").at(-1)).charts[0]).toMatchObject({
        type: "scatter",
        x: { f: "pulse" },
        values: [{ f: "steps" }],
      }),
    );
    expect(JSON.parse(window.localStorage.getItem("kindly.explore") ?? "{}")).toMatchObject({
      codes: ["pulse", "steps"],
      view: "scatter",
    });
    fireEvent.click(screen.getByRole("button", { name: /X und Y tauschen/ }));
    await waitFor(() =>
      expect(settings(sent("/charts").at(-1)).charts[0]).toMatchObject({ x: { f: "steps" }, values: [{ f: "pulse" }] }),
    );
    fireEvent.change(screen.getByLabelText("Diese Ansicht als Tab behalten"), {
      target: { value: "Puls und Schritte" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Als Tab speichern" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/analysis/tab/9/"));
    expect(sent("/explore/tab")[0]?.body).toMatchObject({ name: "Puls und Schritte" });
  });

  it("says what to tick when a view needs more, and narrows the list while searching", async () => {
    show(<ExplorePage asked={{}} onStarted={() => {}} />);
    fireEvent.click(await screen.findByLabelText("X gegen Y"));
    expect(screen.getByText("Für X gegen Y zwei Werte anhaken: der erste ist X, der zweite Y.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Werte suchen"), { target: { value: "schri" } });
    expect(screen.queryByLabelText("HRV")).toBeNull();
    expect(screen.getByLabelText("Schritte")).toBeTruthy();
  });

  it("jumps to a quick choice and to a named period, and keeps the window under a name", async () => {
    const started = vi.fn();
    show(<ExplorePage asked={{ pattern: "hrv" }} onStarted={started} />);
    await waitFor(() =>
      expect(settings(sent("/charts").at(-1)).charts[0]).toMatchObject({ type: "pattern", values: [{ f: "hrv" }] }),
    );
    expect(started).toHaveBeenCalled(); // the address is the plain one again
    fireEvent.click(screen.getByRole("button", { name: "Urlaub" }));
    await waitFor(() =>
      expect(settings(sent("/charts").at(-1)).periods).toEqual([{ start: "2026-08-01", end: "2026-08-20" }]),
    );
    expect(screen.getByRole("button", { name: "Urlaub" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.change(screen.getByLabelText("Name des Zeitraums"), { target: { value: "August" } });
    fireEvent.click(screen.getByRole("button", { name: "Merken" }));
    await waitFor(() =>
      expect(sent("/periods")[0]?.body).toEqual({ name: "August", start: "2026-08-01", end: "2026-08-20" }),
    );
    expect(await screen.findByRole("button", { name: "August" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Diesen Zeitraum löschen: Urlaub" }));
    await waitFor(() => expect(sent("/periods/1", "DELETE").length).toBe(1));
  });
});
