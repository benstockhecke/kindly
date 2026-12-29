import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { CheckupsData, MenData, PressureData, SleepData } from "./api";
import { checkupsRoute, menRoute, pressureRoute, sleepDiaryRoute } from "./route";

// Synthetic: one check-up due, one vaccination done; a week of readings; a day of men's health; two nights.
const checkups: CheckupsData = {
  age: 46,
  lead: "Mit 46: 1 Vorsorge ist fällig.",
  checks: [
    {
      key: "checkup35",
      title: "Gesundheits-Check-up",
      text: "alle drei Jahre",
      who: "",
      state: "due",
      said: "zuletzt am 03.03.2022",
      plannable: true,
    },
  ],
  vaccines: [
    {
      key: "tetanus",
      title: "Tetanus",
      text: "alle zehn Jahre",
      who: "",
      state: "ok",
      said: "zuletzt am 01.05.2020 · wieder im Mai 2030",
      plannable: false,
    },
  ],
  today: "2026-12-12",
};
const pressure: PressureData = {
  today: "2026-12-12",
  slot: "evening",
  average: "128/82",
  average_note: "Mittel aus 12 Messungen · ohne den ersten Tag (So 6.12.)",
  morning: "130/84",
  evening: "126/80",
  days: [
    { day: "So", morning: "134/86", evening: "" },
    { day: "Mo", morning: "130/84", evening: "126/80" },
  ],
  weeks: [
    { span: "6.12.–12.12.", value: "128/82", readings: "12 Messungen" },
    { span: "29.11.–5.12.", value: "131/85", readings: "8 Messungen" },
  ],
  presets: [{ label: "Weniger Salz", href: "/goals/experiments/?preset=less_salt#new-experiment" }],
  threshold: true,
};
const men: MenData = {
  day: "2026-12-12",
  today: "2026-12-12",
  title: "",
  nocturia: 2,
  desire: null,
  erection: null,
  chosen: ["urgency"],
  complaints: [
    { key: "weak_stream", label: "Schwacher Strahl" },
    { key: "urgency", label: "Plötzlicher Drang" },
  ],
  levels: [
    { value: 0, label: "gar nicht" },
    { value: 3, label: "voll" },
  ],
  prostate: true,
  sexuality: true,
  nights: "Nachts zum Wasserlassen auf: im Mittel 1,5-mal",
  often: "Plötzlicher Drang (3)",
  entered: "6 Tage eingetragen.",
  presets: [],
  checkups: true,
};
const sleep: SleepData = {
  day: "2026-12-12",
  today: "2026-12-12",
  title: "",
  bed: "23:00",
  wake: "06:30",
  up: "06:45",
  latency: 20,
  awake: null,
  quality: 3,
  qualities: [
    { value: 1, label: "sehr schlecht" },
    { value: 3, label: "geht so" },
    { value: 5, label: "sehr gut" },
  ],
  efficiency: 86,
  asleep: "6,7 h geschlafen von 7,8 h im Bett",
  regular: "Du stehst sehr regelmäßig auf.",
  entered: "2 Nächte eingetragen",
  rows: [{ day: "2026-12-11", label: "Fr 11.12.", text: "23:10–06:40 · 88 % · Qualität 4/5" }],
  steps_note: "",
  presets: [],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let answers: Record<string, unknown> = {};

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([checkupsRoute(root), pressureRoute(root), menRoute(root), sleepDiaryRoute(root)]),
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
  answers = { checkups, pressure, men, sleep };
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const name = new URL(request.url).pathname.split("/selfcare/")[1]?.split("/")[0] ?? "";
      const answer =
        request.method === "GET"
          ? answers[name]
          : { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("check-ups", () => {
  it("shows what is due in the server's words, notes one as done and plans a reminder", async () => {
    page("/selfcare/checkups/");
    expect(await screen.findByText("Mit 46: 1 Vorsorge ist fällig.")).toBeTruthy();
    const due = within(screen.getByText("Gesundheits-Check-up").closest("li") as HTMLElement);
    expect(due.getByText("fällig").tagName).toBe("STRONG");
    expect(due.getByText(/zuletzt am 03\.03\.2022/)).toBeTruthy();
    expect(screen.getByText(/kindly beurteilt deine Gesundheit nicht/)).toBeTruthy();
    const done = within(screen.getByText("Tetanus").closest("li") as HTMLElement);
    expect(done.queryByRole("button", { name: "In den Kalender", hidden: true })).toBeNull(); // not due: nothing to plan
    fireEvent.change(due.getByLabelText("Erledigt am"), { target: { value: "2026-12-01" } });
    fireEvent.click(due.getByRole("button", { name: "Eintragen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/selfcare/checkups/checkup35/done");
    expect(sent()[0]?.body).toEqual({ day: "2026-12-01" });
    await waitFor(() =>
      expect((due.getByRole("button", { name: "In den Kalender", hidden: true }) as HTMLButtonElement).disabled).toBe(
        false,
      ),
    );
    fireEvent.click(due.getByRole("button", { name: "In den Kalender", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.url).toContain("/api/v1/selfcare/checkups/checkup35/calendar");
  });

  it("asks for the year of birth first", async () => {
    answers.checkups = { ...checkups, age: null, lead: "" };
    setBoot({ formal: true });
    page("/selfcare/checkups/");
    fireEvent.change(await screen.findByLabelText(/Ihr Geburtsjahr/), { target: { value: "1980" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ year: 1980 });
  });
});

describe("blood pressure", () => {
  it("names the guidelines' threshold only where the installation allows it (ADR-0193)", async () => {
    answers = { ...answers, pressure: { ...pressure, threshold: false } };
    page("/selfcare/blood-pressure/");
    expect(await screen.findByText(/Sprich mit deiner Ärztin darüber, was sie für dich bedeuten/)).toBeTruthy();
    expect(screen.queryByText(/135\/85/)).toBeNull();
  });

  it("enters a measurement and shows the week's average without judging it", async () => {
    page("/selfcare/blood-pressure/");
    expect((await screen.findByText("128/82", { selector: ".bp-average" })).textContent).toBe("128/82");
    expect(screen.getByText("Mittel aus 12 Messungen · ohne den ersten Tag (So 6.12.)")).toBeTruthy();
    expect(screen.getByText(/kindly beurteilt deine Werte nicht/)).toBeTruthy();
    expect((screen.getByLabelText("abends") as HTMLInputElement).checked).toBe(true); // the time of day
    expect(screen.getByRole("row", { name: /^Abends – 126\/80$/ })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Weniger Salz" }).getAttribute("href")).toBe(pressure.presets[0]?.href);
    fireEvent.change(screen.getByLabelText("1. oberer Wert"), { target: { value: "129" } });
    fireEvent.change(screen.getByLabelText("1. unterer Wert"), { target: { value: "83" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({
      slot: "evening",
      day: "2026-12-12",
      sys1: "129",
      dia1: "83",
      sys2: "",
      dia2: "",
    });
    await waitFor(() => expect((screen.getByLabelText("1. oberer Wert") as HTMLInputElement).value).toBe("")); // starts anew
  });
});

describe("men's health", () => {
  it("keeps a day's entry and says what was entered in the last four weeks", async () => {
    const router = page("/selfcare/men/?d=2026-12-12");
    expect(await screen.findByText("Nachts zum Wasserlassen auf: im Mittel 1,5-mal")).toBeTruthy();
    expect((screen.getByLabelText("2×") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("Plötzlicher Drang") as HTMLInputElement).checked).toBe(true);
    expect(screen.getByText("Lust und Erektion (nur für dich)")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("4+"));
    fireEvent.click(screen.getByLabelText("Schwacher Strahl"));
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({
      day: "2026-12-12",
      nocturia: 4,
      desire: null,
      erection: null,
      complaints: ["urgency", "weak_stream"],
    });
    await waitFor(() => expect(router.state.location.search).toEqual({ d: "2026-12-12" }));
  });

  it("asks nothing about sexuality without that module", async () => {
    answers.men = { ...men, sexuality: false, entered: "", nights: "", often: "" };
    page("/selfcare/men/");
    expect(await screen.findByText("Noch nichts eingetragen.")).toBeTruthy();
    expect(screen.queryByText(/Lust und Erektion/)).toBeNull();
  });
});

describe("the sleep diary", () => {
  it("saves a night from estimates and shows the two weeks in the server's words", async () => {
    page("/selfcare/sleep-diary/");
    expect(await screen.findByText("86 %")).toBeTruthy();
    expect(screen.getByText("· 6,7 h geschlafen von 7,8 h im Bett")).toBeTruthy();
    expect(screen.getByText("Du stehst sehr regelmäßig auf.")).toBeTruthy();
    expect(screen.getByText(/schau dafür nachts nicht auf die Uhr/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Fr 11.12.", hidden: true }).getAttribute("href")).toBe(
      "/selfcare/sleep-diary/?d=2026-12-11#night",
    );
    fireEvent.change(screen.getByLabelText("Minuten wach in der Nacht"), { target: { value: "15" } });
    fireEvent.click(screen.getByLabelText("sehr gut"));
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({
      day: "2026-12-12",
      bed: "23:00",
      wake: "06:30",
      up: "06:45",
      latency: 20,
      awake: 15,
      quality: 5,
    });
  });

  it("asks for a few nights first", async () => {
    answers.sleep = {
      ...sleep,
      efficiency: null,
      asleep: "",
      regular: "",
      rows: [],
      title: "Die Nacht vor Freitag, 11. Dezember",
      day: "2026-12-11",
    };
    page("/selfcare/sleep-diary/?d=2026-12-11");
    expect(await screen.findByRole("heading", { level: 2, name: "Die Nacht vor Freitag, 11. Dezember" })).toBeTruthy();
    expect(screen.getByText(/Trag ein paar Nächte ein/)).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?d=2026-12-11");
  });
});
