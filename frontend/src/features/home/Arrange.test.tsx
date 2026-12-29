import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Start } from "./api";
import { StartPage } from "./StartPage";

const pending = { kind: "pending" as const };
const start: Start = {
  professional: false,
  greeting: "Hallo",
  day_card: null,
  statement: null,
  notices: [],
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
    { key: "chart", name: "Diagramm", description: "Werte im Verlauf", min: [3, 3], max: [12, 8] },
    { key: "today", name: "Heute", description: "Was heute ansteht", min: [3, 2], max: [6, 8] },
  ],
  widgets: [
    { id: "w1", type: "today", title: "Heute", x: 0, y: 0, w: 6, h: 2, phone: 1, settings: {}, body: pending },
    {
      id: "w2",
      type: "chart",
      title: "Diagramm",
      x: 6,
      y: 0,
      w: 6,
      h: 3,
      phone: 0,
      settings: {
        kind: "line",
        codes: ["obs:loinc:93832-4"],
        days: 90,
        smooth: 7,
        ma: [7],
        trend: false,
        curve: false,
        group: "weekday",
        lag: 0,
        sums: false,
      },
      body: pending,
    },
    {
      id: "w3",
      type: "chart",
      title: "Zweites Diagramm",
      x: 0,
      y: 2,
      w: 6,
      h: 3,
      phone: 3,
      settings: {},
      body: pending,
    },
  ],
};

interface Call {
  method: string;
  url: string;
  body: { widgets?: { id: string; x: number; y: number; w: number; h: number }[]; type?: string } | null;
}
const calls: Call[] = [];
let served: Start = start;

function show(search = "") {
  window.history.replaceState(null, "", `/${search}`);
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <StartPage />
    </QueryClientProvider>,
  );
}
const widget = (name: string) => screen.getByRole("region", { name });
const sent = () => calls.filter((call) => call.method !== "GET");

beforeEach(() => {
  calls.length = 0;
  served = start;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const body = request.method === "GET" ? null : await request.clone().json();
      calls.push({ method: request.method, url: request.url, body });
      let answer: unknown = served;
      if (request.method === "PUT") answer = body; // the server stores what was sent
      if (request.method === "POST") {
        served = {
          ...served,
          widgets: [
            { id: "w9", type: "today", title: "Heute", x: 0, y: 0, w: 6, h: 2, phone: 9, settings: {}, body: pending },
            ...served.widgets,
          ],
        };
        answer = { id: "w9" };
      }
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  document.body.classList.remove("home-editing");
});

describe("customizing the start page", () => {
  it("shows the grid's cells while customizing (request, 2026-12-18", async () => {
    const { container } = show();
    expect(container.querySelector(".home-cells")).toBeNull();
    fireEvent.click(await screen.findByRole("button", { name: "Seite anpassen" }));
    expect(container.querySelectorAll(".home-cells span").length).toBeGreaterThan(0);
    expect(screen.getByText("Reihenfolge auf dem Handy")).toBeTruthy();
  });

  it("shows the tools only while customizing", async () => {
    show();
    const button = await screen.findByRole("button", { name: "Seite anpassen" });
    expect(screen.queryByRole("button", { name: "Entfernen" })).toBeNull();
    expect(document.body.classList.contains("home-editing")).toBe(false);
    fireEvent.click(button);
    expect(screen.getByRole("button", { name: "Fertig" }).getAttribute("aria-expanded")).toBe("true");
    expect(document.body.classList.contains("home-editing")).toBe(true);
    expect(screen.getAllByRole("button", { name: "Entfernen" }).length).toBe(3);
    expect(screen.getByText(/Jede Änderung wird sofort gespeichert/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Fertig" }));
    expect(document.body.classList.contains("home-editing")).toBe(false);
  });

  it("moves a widget with the buttons, stores it at once and says where it is", async () => {
    show("?edit=1"); // as the server leads back after a change of view
    await screen.findByRole("button", { name: "Fertig" });
    expect(window.location.search).toBe("");
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Nach unten" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.url).toContain("/api/v1/home/layout");
    const places = Object.fromEntries((sent()[0]?.body?.widgets ?? []).map((w) => [w.id, [w.x, w.y, w.w, w.h]]));
    // one row down; the chart below it moves down too, nothing floats up (gaps stay, 2026-12-13)
    expect(places).toEqual({ w1: [0, 1, 6, 2], w2: [6, 0, 6, 3], w3: [0, 3, 6, 3] });
    expect(screen.getByText("Heute: Zeile 2, Spalte 1, 6 Spalten breit")).toBeTruthy();
    await waitFor(() => expect(row(widget("Heute"))).toBe(2));
  });

  it("keeps a widget within the sizes of its kind", async () => {
    show("?edit=1");
    await screen.findByRole("button", { name: "Fertig" });
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Breiter" })); // 6 columns is its widest
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Niedriger" })); // 2 rows is its lowest
    await waitFor(() => expect(sent().length).toBe(2));
    for (const call of sent()) expect(call.body?.widgets?.find((w) => w.id === "w1")).toMatchObject({ w: 6, h: 2 });
  });

  it("removes a widget; the others stay where they are", async () => {
    show("?edit=1");
    await screen.findByRole("button", { name: "Fertig" });
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Entfernen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body?.widgets).toEqual([
      { id: "w2", x: 6, y: 0, w: 6, h: 3 },
      { id: "w3", x: 0, y: 2, w: 6, h: 3 },
    ]);
    await waitFor(() => expect(screen.queryByRole("region", { name: "Heute" })).toBeNull());
  });

  it("on a phone a widget is removed while customizing, asked once (request, 2026-12-21", async () => {
    const media = { matches: true, addEventListener: () => {}, removeEventListener: () => {} };
    vi.stubGlobal("matchMedia", () => media);
    show();
    expect(screen.queryByRole("button", { name: "Heute entfernen" })).toBeNull(); // not while only looking
    fireEvent.click(await screen.findByRole("button", { name: "Seite anpassen" }));
    expect(document.body.classList.contains("home-editing")).toBe(false); // a phone does not arrange the grid
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Einstellungen von Heute" }));
    const dialog = await waitFor(() => document.querySelector("dialog.editor--small") as HTMLElement);
    expect(within(dialog).queryByText("Position und Größe")).toBeNull(); // a phone sets only the order
    fireEvent.click(within(dialog).getByRole("button", { name: "Abbrechen", hidden: true }));
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Heute entfernen" }));
    expect(sent().length).toBe(0);
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Behalten" }));
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Heute entfernen" }));
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Entfernen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body?.widgets?.map((w: { id: string }) => w.id)).toEqual(["w2", "w3"]);
    await waitFor(() => expect(screen.queryByRole("region", { name: "Heute" })).toBeNull());
  });

  it("drags a widget by its bar, snapping to the grid, and stores it when dropped", async () => {
    show("?edit=1");
    await screen.findByRole("button", { name: "Fertig" });
    const bar = widget("Zweites Diagramm").querySelector(".widget-bar") as HTMLElement;
    // jsdom's pointer events carry no coordinates: mouse events under the pointer events' names do
    const pointer = (type: string, clientY: number) =>
      fireEvent(bar, new MouseEvent(type, { bubbles: true, cancelable: true, button: 0, clientX: 100, clientY }));
    pointer("pointerdown", 300);
    expect(widget("Zweites Diagramm").className).toContain("is-moving");
    pointer("pointermove", 300 - 2 * 88); // two rows up, onto "Heute"
    expect(row(widget("Zweites Diagramm"))).toBe(1);
    expect(row(widget("Heute"))).toBe(4); // it makes room below
    expect(sent().length).toBe(0); // nothing is stored while dragging
    pointer("pointerup", 300 - 2 * 88);
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body?.widgets?.find((w) => w.id === "w3")).toEqual({ id: "w3", x: 0, y: 0, w: 6, h: 3 });
    expect(widget("Zweites Diagramm").className).not.toContain("is-moving");
  });

  it("adds a widget from the catalogue and marks it", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Seite anpassen" }));
    fireEvent.click(screen.getByRole("button", { name: "+ Widget hinzufügen" }));
    expect(screen.getAllByText("✓ bereits auf deiner Seite, ein weiteres ist möglich").length).toBe(2);
    fireEvent.click(screen.getByRole("button", { name: /Heute.*Was heute ansteht/, hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/home/widgets");
    expect(sent()[0]?.body).toEqual({ type: "today" });
    await waitFor(() => expect(document.querySelector('[data-widget="w9"]')?.className).toContain("is-new"));
    expect(screen.getByText(/„Heute“ steht jetzt oben auf deiner Seite/)).toBeTruthy();
  });

  it("the simple view is a fixed page: only the way to the detailed one", async () => {
    setBoot({ formal: true, csrf: "c1" });
    served = { ...start, fixed: true, kinds: [] };
    show("?edit=1");
    expect(await screen.findByText(/Die einfache Ansicht zeigt eine feste Seite\. Wählen Sie/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Entfernen" })).toBeNull();
    expect(document.body.classList.contains("home-editing")).toBe(false);
    const form = screen.getByRole("form", { name: "Wie viel Detail" }) as HTMLFormElement;
    expect(form.getAttribute("action")).toBe("/view/");
    expect((form.elements.namedItem("csrfmiddlewaretoken") as HTMLInputElement).value).toBe("c1");
    expect((form.elements.namedItem("next") as HTMLInputElement).value).toBe("/?edit=1");
    expect(within(form).getByRole("button", { name: "einfach" }).getAttribute("aria-pressed")).toBe("true");
  });
});

describe("the settings of a widget", () => {
  it("offers what the kind lets choose and stores it typed", async () => {
    show("?edit=1");
    await screen.findByRole("button", { name: "Fertig" });
    fireEvent.click(within(widget("Diagramm")).getByRole("button", { name: "Einstellungen" }));
    const dialog = document.querySelector("dialog.editor--small") as HTMLElement;
    const inside = within(dialog);
    expect((inside.getByLabelText("Art") as HTMLSelectElement).value).toBe("line");
    expect((inside.getByLabelText("Wert 1") as HTMLSelectElement).value).toBe("obs:loinc:93832-4");
    fireEvent.change(inside.getByLabelText("Art"), { target: { value: "box" } });
    fireEvent.change(inside.getByLabelText("Zeitraum"), { target: { value: "30" } });
    fireEvent.click(inside.getByLabelText("28 Tage"));
    fireEvent.click(inside.getByLabelText("Trendgerade"));
    fireEvent.click(inside.getByRole("button", { name: "Speichern", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.url).toContain("/api/v1/home/widgets/w2/settings");
    expect((sent()[0]?.body as { settings?: unknown } | null)?.settings).toMatchObject({
      kind: "box",
      days: 30,
      ma: [7, 28],
      trend: true,
      codes: ["obs:loinc:93832-4"],
    });
    await waitFor(() => expect(document.querySelector("dialog.editor--small")).toBeNull());
  });

  it("lets the person choose every how many hours the assistant looks at its widget (request, 2026-12-17", async () => {
    served = {
      ...start,
      widgets: [
        {
          id: "w5",
          type: "assistant_board",
          title: "Von deinem Assistenten",
          x: 0,
          y: 0,
          w: 6,
          h: 3,
          phone: 0,
          settings: { renew: 24 },
          body: pending,
        },
      ],
    };
    show("?edit=1");
    await screen.findByRole("button", { name: "Fertig" });
    fireEvent.click(within(widget("Von deinem Assistenten")).getByRole("button", { name: "Einstellungen" }));
    const inside = within(document.querySelector("dialog.editor--small") as HTMLElement);
    expect((inside.getByLabelText("Prüfen") as HTMLSelectElement).value).toBe("24");
    fireEvent.change(inside.getByLabelText("Prüfen"), { target: { value: "3" } });
    fireEvent.click(inside.getByRole("button", { name: "Speichern", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect((sent()[0]?.body as { settings?: unknown } | null)?.settings).toEqual({ renew: 3 });
  });

  it("holds position and size as buttons, for touch screens", async () => {
    show("?edit=1");
    await screen.findByRole("button", { name: "Fertig" });
    fireEvent.click(within(widget("Heute")).getByRole("button", { name: "Einstellungen" }));
    const dialog = within(document.querySelector("dialog.editor--small") as HTMLElement);
    expect(dialog.getByText("Dieses Widget hat keine Einstellungen.")).toBeTruthy();
    fireEvent.click(dialog.getByRole("button", { name: "↓ nach unten", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body?.widgets?.find((w) => w.id === "w1")).toMatchObject({ y: 1 });
    fireEvent.click(dialog.getByRole("button", { name: "Abbrechen", hidden: true }));
    await waitFor(() => expect(document.querySelector("dialog.editor--small")).toBeNull());
  });
});

describe("what stands around the widgets", () => {
  it("shows early signs in the server's words, the way around once and what is new until closed", async () => {
    served = {
      ...start,
      intro: true,
      news: { version: "0.33.0", items: ["Die Startseite lädt schneller."] },
      early: {
        heading: "Deine Einträge haben sich gemeinsam verändert",
        signs: ["Weniger Schlaf seit fünf Tagen"],
        note: "Das kann viele Gründe haben.",
        crisis_plan: { label: "Mein Krisenplan", href: "/mind/crisis/" },
      },
    };
    window.localStorage.clear();
    show();
    expect(await screen.findByText("Weniger Schlaf seit fünf Tagen")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Mein Krisenplan" }).getAttribute("href")).toBe("/mind/crisis/");
    expect(screen.getByRole("heading", { name: "Was du wo findest" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Verstanden" }));
    expect(screen.queryByRole("heading", { name: "Was du wo findest" })).toBeNull();
    expect(document.cookie).toContain("kindly_nav_intro=1");
    expect(screen.getByText("Neu in 0.33.0: 1 Änderung")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sag es uns", hidden: true }).hasAttribute("data-feedback-open")).toBe(
      true,
    );
    fireEvent.click(screen.getByRole("button", { name: "Bis zum nächsten Update ausblenden" }));
    expect(screen.queryByText("Neu in 0.33.0: 1 Änderung")).toBeNull();
    expect(window.localStorage.getItem("kindly-news-closed")).toBe("0.33.0"); // only that it was closed
  });
});

describe("while ill", () => {
  it("leads straight to entering symptoms and temperature (request, 2026-12-14", async () => {
    served = {
      ...start,
      ill: {
        heading: "Du bist krank: Tag 3",
        status: "Heute noch nichts eingetragen.",
        warnings: ["Hohes Fieber."],
        symptoms: "/ill/#ill-day",
        temperature: "/ill/#ill-temperature",
        page: "/ill/",
      },
    };
    show();
    expect(await screen.findByRole("heading", { name: "Du bist krank: Tag 3" })).toBeTruthy();
    expect(screen.getByText("Hohes Fieber.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Beschwerden eintragen" }).getAttribute("href")).toBe("/ill/#ill-day");
    expect(screen.getByRole("link", { name: "Temperatur eintragen" }).getAttribute("href")).toBe(
      "/ill/#ill-temperature",
    );
  });
});

/** The arranged row a widget is shown in (Grid.tsx sets --y in fine rows of 8 px, 11 to an arranged row). */
function row(element: HTMLElement): number {
  return (Number(element.style.getPropertyValue("--y")) - 1) / 11 + 1;
}
