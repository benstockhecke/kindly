import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Women } from "./api";
import { menopauseRoute, readSearch, womenRoute } from "./route";

// Synthetic: a cycle page with one period entered, and the menopause page in its three tabs.
const level = (labels: string[]) => labels.map((label, value) => ({ value, label }));
const base: Women = {
  phase: "cycle",
  phases: [
    { key: "cycle", label: "Zyklus" },
    { key: "pregnant", label: "Schwanger" },
  ],
  due: null,
  birth: null,
  day: "2026-12-12",
  today: "2026-12-12",
  day_title: "",
  tab: "today",
  tabs: [],
  entry: {
    bleeding: 3,
    cramps: null,
    symptoms: ["headache"],
    bbt: "",
    bbt_disturbed: false,
    lh: null,
    hot_flushes: null,
    night_sweats: null,
    hot_flush_severity: null,
    hot_flush_bother: null,
    triggers: [],
  },
  bleeding_levels: level(["keine", "Schmierblutung", "leicht", "mittel", "stark"]),
  cramp_levels: level(["keine", "leicht", "spürbar", "stark"]),
  symptoms: [
    { key: "headache", label: "Kopfschmerzen" },
    { key: "tired", label: "Müde" },
  ],
  triggers: [{ key: "coffee", label: "Kaffee" }],
  cycle: {
    known: true,
    lines: [
      "Tag 3 des Zyklus (Periode begann am 10. Dezember).",
      "Nächste Periode etwa am Donnerstag, 7. Januar.",
      "Deine Zyklen: 28 Tage, Perioden von etwa 5 Tagen.",
    ],
  },
  calendar: {
    title: "Dezember 2026",
    month: "2026-12",
    chosen: false,
    previous: { month: "2026-11", name: "November" },
    following: { month: "2027-01", name: "Januar" },
    weekdays: [
      { short: "Fr", long: "Freitag" },
      { short: "Sa", long: "Samstag" },
      { short: "So", long: "Sonntag" },
    ],
    weeks: [
      [
        {
          day: "2026-12-11",
          label: "11.",
          inside: true,
          today: false,
          future: false,
          state: "period",
          predicted: false,
          marks: false,
        },
        {
          day: "2026-12-12",
          label: "12.",
          inside: true,
          today: true,
          future: false,
          state: "",
          predicted: false,
          marks: true,
        },
        {
          day: "2026-12-13",
          label: "13.",
          inside: true,
          today: false,
          future: true,
          state: "",
          predicted: true,
          marks: false,
        },
      ],
    ],
  },
  pregnancy: null,
  after: null,
  last_bleeding: "",
  insight: null,
  body: null,
};
const menopause: Women = {
  ...base,
  phase: "menopause",
  phases: [],
  tabs: [
    { key: "today", label: "Heute", icon: "notebook-pen" },
    { key: "insight", label: "Auswertung", icon: "chart-spline" },
    { key: "body", label: "Herz und Stimmung", icon: "heart-pulse" },
  ],
  entry: { ...base.entry, bleeding: null, symptoms: [], hot_flushes: 4, triggers: ["coffee"] },
  cycle: null,
  calendar: null,
  last_bleeding: "Letzte Blutung: 01.03.2026 (9 Monate her).",
};

const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Women = base;

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([womenRoute(root), menopauseRoute(root)]),
    history: createMemoryHistory({ initialEntries: [at] }),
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
  shown = base;
  setBoot({ formal: false });
  Element.prototype.scrollIntoView = () => {}; // the test environment has none
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const answer =
        request.method === "GET"
          ? shown
          : { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("cycle and pregnancy", () => {
  it("reads the address strictly", () => {
    expect(readSearch({ d: "2026-12-12", m: "2026-11", tab: "body" })).toEqual({
      d: "2026-12-12",
      m: "2026-11",
      tab: "body",
    });
    expect(readSearch({ d: "x", m: "2026", tab: "today" })).toEqual({});
  });

  it("says the cycle is an estimate, and shows the calendar's days in words", async () => {
    page("/women/?m=2026-12");
    expect(await screen.findByText("Nächste Periode etwa am Donnerstag, 7. Januar.")).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?page=cycle&d=&m=2026-12&tab=");
    expect(screen.getByText(/keine Verhütungsmethode und keine Aussage über fruchtbare Tage/)).toBeTruthy();
    const cells = screen.getAllByRole("cell");
    expect(cells[0]?.className).toContain("is-period");
    expect(within(cells[0] as HTMLElement).getByText("Periode").className).toBe("visually-hidden");
    expect(cells[1]?.getAttribute("aria-current")).toBe("date");
    expect(within(cells[1] as HTMLElement).getByText("mit Einträgen")).toBeTruthy();
    expect(within(cells[2] as HTMLElement).getByText("erwartet")).toBeTruthy();
    expect(within(cells[2] as HTMLElement).queryByRole("link")).toBeNull(); // a day to come
    expect(
      within(cells[0] as HTMLElement)
        .getByRole("link")
        .getAttribute("href"),
    ).toBe("/women/?d=2026-12-11&m=2026-12#day");
    expect(screen.getByRole("link", { name: "← November" }).getAttribute("href")).toBe("/women/?m=2026-11");
  });

  it("saves the day's entry and the phase of life", async () => {
    const router = page("/women/");
    expect(((await screen.findByLabelText("mittel")) as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByLabelText("Müde"));
    fireEvent.change(screen.getByLabelText("Basaltemperatur (°C)"), { target: { value: "36,45" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern" }).at(-1) as HTMLElement);
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/women/day");
    expect(sent()[0]?.body).toMatchObject({
      day: "2026-12-12",
      bleeding: 3,
      symptoms: ["headache", "tired"],
      bbt: "36,45",
      lh: null,
    });
    await waitFor(() => expect(router.state.location.search).toEqual({ d: "2026-12-12" }));
    await waitFor(() =>
      expect(
        (screen.getAllByRole("button", { name: "Speichern", hidden: true })[0] as HTMLButtonElement).disabled,
      ).toBe(false),
    );
    fireEvent.click(screen.getByLabelText("Schwanger"));
    fireEvent.change(screen.getByLabelText("oder erster Tag der letzten Periode"), { target: { value: "2026-10-01" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern", hidden: true })[0] as HTMLElement);
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.body).toEqual({ phase: "pregnant", due: "", lmp: "2026-10-01", birth: "" });
  });

  it("shows the pregnancy week with the usual appointments, which can go into the calendar", async () => {
    shown = {
      ...base,
      phase: "pregnant",
      due: "2027-07-08",
      cycle: null,
      calendar: null,
      pregnancy: {
        title: "SSW 10+2 · 1. Trimester",
        left: "208 Tage bis zum errechneten Termin (8. Juli 2027). Vorsorge alle vier Wochen.",
        checkups: [
          {
            label: "Erstuntersuchung",
            span: "Wochen 5 bis 8 (5.11. bis 2.12.2026)",
            now: false,
            past: true,
            day: "2026-11-05",
          },
          {
            label: "Erster Ultraschall",
            span: "Wochen 9 bis 12 (3.12. bis 30.12.2026)",
            now: true,
            past: false,
            day: "2026-12-03",
          },
        ],
      },
    };
    setBoot({ formal: true });
    page("/women/");
    expect(await screen.findByRole("heading", { level: 2, name: "SSW 10+2 · 1. Trimester" })).toBeTruthy();
    expect(screen.queryByRole("heading", { level: 2, name: "Heute" })).toBeNull(); // no day's entry in pregnancy
    expect(screen.queryByRole("button", { name: "in den Kalender: Erstuntersuchung" })).toBeNull(); // past
    fireEvent.click(screen.getByRole("button", { name: "in den Kalender: Erster Ultraschall" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ day: "2026-12-03", label: "Erster Ultraschall" });
  });
});

describe("the menopause", () => {
  it("takes the day's entry with hot flushes and what was there that day", async () => {
    shown = menopause;
    page("/women/menopause/");
    expect(await screen.findByText("Letzte Blutung: 01.03.2026 (9 Monate her).")).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?page=menopause&d=&m=&tab=");
    expect(screen.getByRole("link", { name: "Auswertung" }).getAttribute("href")).toBe("/women/menopause/?tab=insight");
    expect(screen.getByRole("link", { name: "Heute" }).getAttribute("aria-current")).toBe("page");
    expect((screen.getByLabelText("Hitzewallungen heute (Anzahl)") as HTMLInputElement).value).toBe("4");
    expect((screen.getByLabelText("Kaffee") as HTMLInputElement).checked).toBe(true);
    fireEvent.click(within(screen.getByRole("group", { name: "Die stärkste" })).getByLabelText("mittelstark"));
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toMatchObject({
      hot_flushes: 4,
      hot_flush_severity: 2,
      triggers: ["coffee"],
      bleeding: null,
    });
  });

  it("compares the person's days without naming a cause, and offers self-experiments", async () => {
    shown = {
      ...menopause,
      tab: "insight",
      last_bleeding: "",
      calendar: { ...(base.calendar as NonNullable<Women["calendar"]>), chosen: true },
      insight: {
        trigger_days: [{ label: "Kaffee", on_days: "6,0 (8)", other_days: "3,0 (12)" }],
        since_meds: [
          {
            title: "Seit Synthetic hormone 1 mg (01.11.2026)",
            rows: [
              {
                text: "Hitzewallungen: 6,0 in den vier Wochen davor, 2,5 seitdem",
                verdict: "deutlich anders",
                clear: true,
              },
            ],
          },
        ],
        presets: [{ label: "Kein Alkohol am Abend", href: "/goals/experiments/?preset=no_alcohol#new-experiment" }],
      },
    };
    page("/women/menopause/?tab=insight&m=2026-12");
    expect(await screen.findByRole("row", { name: "Kaffee 6,0 (8) 3,0 (12)" })).toBeTruthy();
    expect(screen.getByText(/nicht, was was ausgelöst hat/)).toBeTruthy();
    expect(screen.getByText("deutlich anders").tagName).toBe("STRONG");
    expect(screen.getByRole("link", { name: "Kein Alkohol am Abend" }).getAttribute("href")).toContain(
      "preset=no_alcohol",
    );
    expect(screen.queryByRole("heading", { level: 2, name: "Heute" })).toBeNull();
    expect((document.getElementById("calendar") as HTMLDetailsElement).open).toBe(true); // a month was asked for
    expect(screen.getByRole("link", { name: "← November" }).getAttribute("href")).toBe(
      "/women/menopause/?tab=insight&m=2026-11#calendar",
    );
  });

  it("shows own values without assessment, suggests strength training and reminds of questionnaires", async () => {
    shown = {
      ...menopause,
      tab: "body",
      last_bleeding: "",
      body: {
        strength: "",
        pressure: "Blutdruck: 128/82 mmHg im Mittel (letzte 30 Tage, 6 Messungen)",
        lab: [],
        lab_on: true,
        strength_offer: true,
        reminders: [
          { key: "mrs", name: "MRS", on: true },
          { key: "phq9", name: "PHQ-9", on: false },
        ],
      },
    };
    page("/women/menopause/?tab=body");
    expect(await screen.findByText(/Blutdruck: 128\/82 mmHg im Mittel/)).toBeTruthy();
    expect(screen.getByText("Krafttraining: noch keine Trainings aus einer verbundenen Datenquelle")).toBeTruthy();
    expect(screen.getByText(/Deine eigenen Werte, ohne Bewertung/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "In meinem Wochenplan vorschlagen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/women/strength");
    await waitFor(() =>
      expect((screen.getByRole("button", { name: "Monatlich an PHQ-9 erinnern" }) as HTMLButtonElement).disabled).toBe(
        false,
      ),
    );
    fireEvent.click(screen.getByRole("button", { name: "Monatlich an PHQ-9 erinnern" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.url).toContain("/api/v1/questionnaires/phq9/reminder");
    expect(sent()[1]?.body).toEqual({ every: 30 });
    await waitFor(() =>
      expect((screen.getByRole("button", { name: "Erinnerung ausschalten: MRS" }) as HTMLButtonElement).disabled).toBe(
        false,
      ),
    );
    fireEvent.click(screen.getByRole("button", { name: "Erinnerung ausschalten: MRS" }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(sent()[2]?.body).toEqual({ every: null });
  });
});
