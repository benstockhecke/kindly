import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { CarePlan, PlanTask } from "./api";
import { PlanPage } from "./PlanPage";

// Synthetic: a suggested training plan kindly may adapt, a current one in its third week, a task, a questionnaire.
const base: PlanTask = {
  uid: "00000000-0000-4000-8000-000000000001",
  kind: "homework",
  title: "Atemübung",
  meta: "Aufgabe · 18:00 · von 01.12.2026",
  note: "",
  amount: "",
  amount_suggested: false,
  reasons: "",
  help: "",
  adapt_stopped: false,
  exercises: [],
  progress: "3 von 10 Tagen",
  feedback: [],
  history: [],
  replaces: false,
  ticked: false,
  href: "",
  hevy: "",
  hevy_missing: [],
  can_keep: false,
  adapt_switch: "",
  adapt_fixed: null,
  links: [],
  link_to: [{ source: "todoist", label: "Todoist (Inbox)", status: "" }],
  ask: null,
  ask_day: "",
};
const suggested: PlanTask = {
  ...base,
  uid: "00000000-0000-4000-8000-000000000002",
  kind: "training",
  title: "Rückenkraft",
  meta: "Trainingsplan · 17:00 · von 11.12.2026 · vorgeschlagen von Dr. Synthetic",
  amount: "kindly darf die Menge dieses Plans Woche für Woche anpassen, zwischen 80 % und 120 %.",
  amount_suggested: true,
  exercises: ["Kreuzheben: 3 × 8 · 40 kg"],
  progress: "",
  replaces: true,
  link_to: [],
};
const training: PlanTask = {
  ...base,
  uid: "00000000-0000-4000-8000-000000000003",
  kind: "training",
  title: "Beine",
  meta: "Trainingsplan · 17:00 · von 20.11.2026",
  amount: "Diese Woche: 95 % des Plans",
  reasons: "die Einheiten waren sehr hart",
  help: '<aside class="help-line">Telefonseelsorge <a href="tel:08001110111">0800 111 0 111</a></aside>',
  exercises: ["Kniebeuge: 3 × 9 · 57 kg"],
  feedback: [{ day: "Mi 09.12.", effort: "9", mood: "etwas schlechter" }],
  history: [
    { week: "von 07.12.", level: 95, why: "die Einheiten waren sehr hart" },
    { week: "von 30.11.", level: 100, why: "" },
  ],
  ticked: true,
  hevy: "done",
  hevy_missing: ["Kniebeuge"],
  can_keep: true,
  adapt_switch: "off",
  links: [{ source: "habitify", label: "Habitify", status: "done" }],
  link_to: [],
  ask: "2026-12-09",
  ask_day: "9. Dezember 2026",
};
const own: PlanTask = {
  ...training,
  uid: "00000000-0000-4000-8000-000000000005",
  title: "Arme",
  amount: "",
  reasons: "",
  help: "",
  history: [],
  feedback: [],
  ticked: false,
  hevy: "failed",
  hevy_missing: [],
  can_keep: false,
  adapt_switch: "on",
  links: [],
  ask: null,
  ask_day: "",
};
const questionnaire: PlanTask = {
  ...base,
  uid: "00000000-0000-4000-8000-000000000004",
  kind: "questionnaire",
  title: "Fragebogen PHQ-9",
  href: "/questionnaires/phq9/",
  progress: "2-mal ausgefüllt",
  link_to: [],
};
const ended: PlanTask = { ...base, uid: "00000000-0000-4000-8000-000000000006", title: "Spaziergang", link_to: [] };
const plan: CarePlan = {
  suggested: [suggested],
  active: [base, training, own, questionnaire],
  ended: [ended],
  moods: [
    { key: 1, label: "etwas schlechter" },
    { key: 3, label: "etwas besser" },
  ],
  measurable: [{ key: "loinc:8480-6", label: "Blutdruck systolisch" }],
  instruments: [{ key: "phq9", label: "PHQ-9: Stimmung" }],
  weekdays: ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"].map((label, key) => ({ key, label })),
  today: "2026-12-11",
  adapt_allowed: true,
  adapt_bounds: [50, 150],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let served: CarePlan = plan;
let outcome: unknown = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <PlanPage />
    </QueryClientProvider>,
  );
}
const sent = () => calls.filter((call) => call.method !== "GET");
const row = (title: string) =>
  within(screen.getByText(title, { selector: "li > strong" }).closest("li") as HTMLElement);
const form = (name: string) =>
  within(screen.getByText(name, { selector: "summary .h2-like" }).closest("details") as HTMLElement);

beforeEach(() => {
  calls.length = 0;
  served = plan;
  outcome = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      return new Response(JSON.stringify(request.method === "GET" ? served : outcome), {
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("my plan", () => {
  it("shows a suggestion with what kindly may do, and the person decides", async () => {
    show();
    await screen.findByText("Rückenkraft");
    const offer = row("Rückenkraft");
    expect(offer.getByText(/vorgeschlagen von Dr\. Synthetic/)).toBeTruthy();
    expect(offer.getByText(/kindly darf die Menge dieses Plans/).closest("strong")).toBeNull();
    expect(offer.getByText("Kreuzheben: 3 × 8 · 40 kg")).toBeTruthy();
    expect(offer.getByText("ersetzt den bisherigen Plan; der endet, wenn du annimmst")).toBeTruthy();
    fireEvent.click(offer.getByRole("button", { name: "Annehmen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain(`/api/v1/careplan/${suggested.uid}/accept`);
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
  });

  it("shows this week's amount in the server's words, the line to help, and only what the server offers", async () => {
    show();
    await screen.findByText("Beine");
    const legs = row("Beine");
    expect(legs.getByText("Diese Woche: 95 % des Plans").tagName).toBe("STRONG");
    expect(legs.getByRole("link", { name: "0800 111 0 111" })).toBeTruthy();
    expect(legs.getByText("✓ heute")).toBeTruthy();
    expect(legs.queryByRole("button", { name: "✓ heute erledigt" })).toBeNull();
    expect(legs.getByText("in Hevy nicht gefunden: Kniebeuge")).toBeTruthy();
    expect(legs.getByText("⇄ Habitify").className).toBe("badge badge--ok");
    expect(legs.queryByText("Auch in einer anderen App")).toBeNull();
    expect(legs.getByRole("row", { name: "Mi 09.12. 9 etwas schlechter" })).toBeTruthy();
    fireEvent.click(legs.getByRole("button", { name: "Menge der letzten Woche behalten" }));
    fireEvent.click(legs.getByRole("button", { name: "Anpassen beenden" }));
    fireEvent.click(legs.getByRole("button", { name: "Verbindung beenden" }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(sent().map((call) => call.url.split("/").pop())).toEqual(["keep", "adapt_off", "unlink"]);
    expect(sent()[2]?.body).toMatchObject({ source: "habitify" });
    // "How was it?" for the session the server names
    expect(legs.getByText("Einheit vom 9. Dezember 2026")).toBeTruthy();
    fireEvent.change(legs.getByLabelText(/Anstrengung von 0/), { target: { value: "7" } });
    fireEvent.change(legs.getByLabelText("Stimmung danach"), { target: { value: "3" } });
    fireEvent.click(legs.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(4));
    expect(sent()[3]?.body).toMatchObject({ day: "2026-12-09", effort: "7", mood: "3" });
  });

  it("ticks a task, links it with another app and starts the adapting with the person's bounds", async () => {
    show();
    await screen.findByText("Atemübung");
    const task = row("Atemübung");
    fireEvent.click(task.getByRole("button", { name: "✓ heute erledigt" }));
    fireEvent.change(task.getByLabelText("Titel dort"), { target: { value: "Übung" } });
    fireEvent.click(task.getByRole("button", { name: "Dort einrichten", hidden: true }));
    const arms = row("Arme");
    expect(arms.getByText(/Hevy hat es nicht übernommen/)).toBeTruthy();
    fireEvent.change(arms.getByLabelText("Niedrigste Menge (%)"), { target: { value: "70" } });
    fireEvent.click(arms.getByRole("button", { name: "Anpassen starten", hidden: true }));
    fireEvent.click(arms.getByRole("button", { name: "Als Routine in Hevy anlegen" }));
    await waitFor(() => expect(sent().length).toBe(4));
    expect(sent().map((call) => call.url.split("/").pop())).toEqual(["tick", "link", "adapt_on", "hevy"]);
    expect(sent()[1]?.body).toMatchObject({ source: "todoist", title: "Übung" });
    expect(sent()[2]?.body).toMatchObject({ adapt_low: "70", adapt_high: "120" });
    expect(row("Fragebogen PHQ-9").getByRole("link", { name: "Ausfüllen" }).getAttribute("href")).toBe(
      "/questionnaires/phq9/",
    );
    fireEvent.click(row("Spaziergang").getByRole("button", { name: "Löschen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(5));
    expect(sent()[4]?.url).toContain(`/api/v1/careplan/${ended.uid}/delete`);
  });

  it("adds a task, a measuring and a training plan as the forms say", async () => {
    show();
    await screen.findByText("Atemübung");
    const task = form("Eine Aufgabe");
    fireEvent.change(task.getByLabelText("Was"), { target: { value: "Synthetic walk" } });
    fireEvent.click(task.getByLabelText("Mi"));
    fireEvent.click(task.getByRole("button", { name: "Hinzufügen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toMatch(/\/api\/v1\/careplan$/);
    expect(sent()[0]?.body).toEqual({
      kind: "homework",
      title: "Synthetic walk",
      note: "",
      weekdays: [2],
      times: ["18:00"],
      start: "2026-12-11",
      days: "",
    });
    await waitFor(() => expect((form("Eine Aufgabe").getByLabelText("Was") as HTMLInputElement).value).toBe("")); // starts anew
    fireEvent.click(form("Messen").getByRole("button", { name: "Hinzufügen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.body).toEqual({
      kind: "measure",
      concept: "loinc:8480-6",
      times: ["08:00", "20:00"],
      note: "",
      start: "2026-12-11",
      days: "14",
    });
    const training = form("Trainingsplan");
    fireEvent.change(training.getByLabelText("Name des Plans"), { target: { value: "Synthetic strength" } });
    fireEvent.change(training.getAllByLabelText("Übung")[0] as HTMLElement, { target: { value: "Squat" } });
    fireEvent.change(training.getAllByLabelText("Wiederholungen")[0] as HTMLElement, { target: { value: "10" } });
    fireEvent.click(training.getByLabelText(/kindly darf Wiederholungen und Gewicht/));
    fireEvent.click(training.getByRole("button", { name: "Hinzufügen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(sent()[2]?.body).toMatchObject({
      kind: "training",
      title: "Synthetic strength",
      exercises: [{ name: "Squat", sets: "3", reps: "10", weight: "" }],
      adapt: true,
      adapt_low: "80",
      adapt_high: "120",
      times: ["17:00"],
    });
  });

  it("keeps what was typed when the server refuses, and offers no adapting where it is not allowed", async () => {
    outcome = { saved: false, said: [{ level: "error", text: "Bitte mindestens eine Übung eintragen.", html: false }] };
    served = { ...plan, suggested: [], active: [], ended: [], adapt_allowed: false };
    setBoot({ formal: true });
    show();
    expect(await screen.findByText("Noch nichts in Ihrem Plan.")).toBeTruthy();
    const training = form("Trainingsplan");
    expect(training.queryByText("Menge anpassen")).toBeNull();
    fireEvent.change(training.getByLabelText("Name des Plans"), { target: { value: "Synthetic" } });
    fireEvent.click(training.getByRole("button", { name: "Hinzufügen", hidden: true }));
    expect(await screen.findByText("Bitte mindestens eine Übung eintragen.")).toBeTruthy();
    expect((form("Trainingsplan").getByLabelText("Name des Plans") as HTMLInputElement).value).toBe("Synthetic");
  });
});
