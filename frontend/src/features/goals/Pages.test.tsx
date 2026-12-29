import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Choices, GoalsData, Trial, TrialsData } from "./api";
import { goalsRoute, trialsRoute } from "./route";

// Synthetic: a goal for the weight with a trend, one without values, a running and a finished self-experiment.
const choices: Choices = {
  common: [
    { code: "loinc:93832-4", name: "Schlafdauer (Nacht)", short: "Schlafdauer" },
    { code: "loinc:40443-4", name: "Ruhepuls", short: "Ruhepuls" },
  ],
  groups: [
    { label: "Schlaf", items: [{ code: "loinc:93832-4", name: "Schlafdauer (Nacht)", short: "" }] },
    { label: "Herz", items: [{ code: "loinc:40443-4", name: "Ruhepuls", short: "" }] },
  ],
};
const running: Trial = {
  uid: "11111111-1111-4111-8111-111111111111",
  title: "Kein Kaffee nach 14 Uhr",
  change: "auch kein Schwarztee",
  when: "09.12.2026–22.12.2026 · Tag 3 von 14",
  running: true,
  upcoming: false,
  watched: ["Schlafdauer"],
  results: [
    {
      name: "Schlafdauer (Nacht)",
      measured: true,
      before: "6,8",
      during: "7,4",
      n_before: 12,
      n_during: 9,
      verdict: "deutlich anders",
      clear: true,
    },
    {
      name: "Ruhepuls",
      measured: false,
      before: "",
      during: "",
      n_before: 0,
      n_during: 0,
      verdict: "noch zu wenige Tage mit Wert (mindestens 5 je Phase)",
      clear: false,
    },
  ],
};
const done: Trial = {
  ...running,
  uid: "22222222-2222-4222-8222-222222222222",
  title: "Früher ins Bett",
  change: "",
  when: "01.11.2026–14.11.2026",
  running: false,
  results: [],
};
const goals: GoalsData = {
  goals: [
    {
      id: 4,
      name: "Körpergewicht",
      href: "/values/value/loinc:29463-7/",
      values: true,
      summary: "Bisher 86, Ziel 80 kg. Bis 25.12.2026.",
      trend: "Trend: -0,7 pro Woche. In diesem Tempo etwa im Februar 2027.",
      needed: "Bis zum gewählten Tag braucht das 3 pro Woche.",
      warning: "Das ist schneller als die übliche Empfehlung.",
    },
    {
      id: 5,
      name: "Ruhepuls",
      href: "/values/value/loinc:40443-4/",
      values: false,
      summary: "Ziel 55 /min. In den letzten Wochen keine Werte.",
      trend: "",
      needed: "",
      warning: "",
    },
  ],
  experiments: [running],
  experiments_done: [done],
  choices,
};
const trials: TrialsData = {
  experiments: [running],
  choices,
  preset_goals: [{ title: "Besser schlafen", presets: [{ key: "no_coffee", title: "Kein Kaffee nach 14 Uhr" }] }],
  preset: null,
  ticked: [],
  missing: "",
  start: "2026-12-11",
};
const withPreset: TrialsData = {
  ...trials,
  preset: { key: "no_coffee", title: "Kein Kaffee nach 14 Uhr", change: "Koffein nur vormittags", days: 21 },
  ticked: ["loinc:93832-4"],
  missing: "Für einen dieser Werte gibt es noch keine Einträge.",
  start: "2026-12-25",
};

const calls: { method: string; url: string; body: unknown }[] = [];
let outcome: unknown = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([goalsRoute(root), trialsRoute(root)]),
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
const card = (name: string) =>
  within(screen.getByRole("heading", { level: 2, name }).closest("article") as HTMLElement);

beforeEach(() => {
  calls.length = 0;
  outcome = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = ["GET", "DELETE"].includes(request.method) ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const url = new URL(request.url);
      const answer =
        request.method !== "GET"
          ? outcome
          : !url.pathname.endsWith("/experiments")
            ? goals
            : url.searchParams.get("preset")
              ? withPreset
              : trials;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("goals", () => {
  it("shows where each goal stands in the server's words, and the self-experiments marked", async () => {
    page("/goals/");
    await screen.findByRole("heading", { level: 2, name: "Körpergewicht" });
    const weight = card("Körpergewicht");
    expect(weight.getByText(/Bisher 86, Ziel 80 kg\. Bis 25\.12\.2026\./)).toBeTruthy();
    expect(weight.getByRole("link", { name: "Verlauf ansehen" }).getAttribute("href")).toBe(
      "/values/value/loinc:29463-7/",
    );
    expect(weight.getByText("Trend: -0,7 pro Woche. In diesem Tempo etwa im Februar 2027.")).toBeTruthy();
    expect(weight.getByText("Das ist schneller als die übliche Empfehlung.").tagName).toBe("STRONG");
    expect(card("Ruhepuls").getByText("Ziel 55 /min. In den letzten Wochen keine Werte.").className).toBe("muted");
    expect(card("Ruhepuls").queryByRole("link")).toBeNull();
    const trial = card("Kein Kaffee nach 14 Uhr");
    expect(trial.getByText("Selbstversuch")).toBeTruthy();
    expect(trial.getByText("auch kein Schwarztee · 09.12.2026–22.12.2026 · Tag 3 von 14")).toBeTruthy();
    expect(trial.getByRole("link", { name: "Ergebnis bisher" }).getAttribute("href")).toBe(
      `/goals/experiments/#exp-${running.uid}`,
    );
    expect(screen.getByRole("link", { name: "Früher ins Bett", hidden: true }).getAttribute("href")).toBe(
      `/goals/experiments/#exp-${done.uid}`,
    );
    expect(screen.getByText(/Ein Ziel für einen Wert, und wie schnell du dorthin kommst\. kindly schaut/)).toBeTruthy();
  });

  it("sets a goal as typed and removes one", async () => {
    page("/goals/");
    await screen.findByRole("heading", { level: 2, name: "Körpergewicht" });
    fireEvent.change(screen.getByLabelText("Wert"), { target: { value: "loinc:40443-4" } });
    fireEvent.change(screen.getByLabelText("Ziel"), { target: { value: "54,5" } });
    fireEvent.change(screen.getByLabelText("Bis (optional)"), { target: { value: "2027-01-31" } });
    fireEvent.click(screen.getByRole("button", { name: "Ziel setzen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toMatch(/\/api\/v1\/goals$/);
    expect(sent()[0]?.body).toEqual({ concept: "loinc:40443-4", target: "54,5", by_date: "2027-01-31" });
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
    fireEvent.click(card("Ruhepuls").getByRole("button", { name: "Ziel entfernen" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.method).toBe("DELETE");
    expect(sent()[1]?.url).toMatch(/\/api\/v1\/goals\/5$/);
  });
});

describe("self-experiments", () => {
  it("shows the comparison in the server's words and what it cannot rule out", async () => {
    page("/goals/experiments/");
    await screen.findByRole("heading", { level: 2, name: "Kein Kaffee nach 14 Uhr" });
    const trial = card("Kein Kaffee nach 14 Uhr");
    expect(trial.getByText("deutlich anders").tagName).toBe("STRONG");
    expect(trial.getByText("noch zu wenige Tage mit Wert (mindestens 5 je Phase)").getAttribute("colspan")).toBe("3");
    expect(trial.getByText("(12)")).toBeTruthy();
    expect(
      trial.getByText(/Er kann Erwartung, andere gleichzeitige Veränderungen oder Zufall nicht ausschließen\./),
    ).toBeTruthy();
    expect(document.getElementById(`exp-${running.uid}`)).toBeTruthy();
    fireEvent.click(trial.getByRole("button", { name: "Löschen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("DELETE");
    expect(sent()[0]?.url).toContain(`/api/v1/goals/experiments/${running.uid}`);
  });

  it("fills the form from a ready-made one, and starts it with the ticked and the chosen values", async () => {
    const router = page("/goals/experiments/?preset=no_coffee");
    const title = (await screen.findByLabelText("Was probierst du aus?")) as HTMLInputElement;
    expect(calls[0]?.url).toContain("preset=no_coffee");
    expect(title.value).toBe("Kein Kaffee nach 14 Uhr");
    expect((screen.getByLabelText("Wie genau (optional)") as HTMLInputElement).value).toBe("Koffein nur vormittags");
    expect((screen.getByLabelText("Schlafdauer") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("Ruhepuls") as HTMLInputElement).checked).toBe(false);
    expect(screen.getByText("Für einen dieser Werte gibt es noch keine Einträge.")).toBeTruthy();
    expect((screen.getByLabelText("Beginn") as HTMLInputElement).value).toBe("2026-12-25");
    expect(screen.getByRole("link", { name: "Kein Kaffee nach 14 Uhr" }).getAttribute("aria-current")).toBe("page");
    expect((document.getElementById("new-experiment") as HTMLDetailsElement).open).toBe(true);
    fireEvent.change(screen.getAllByLabelText("Weiterer Wert")[0] as HTMLElement, {
      target: { value: "loinc:40443-4" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Selbstversuch starten" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({
      title: "Kein Kaffee nach 14 Uhr",
      change: "Koffein nur vormittags",
      outcomes: ["loinc:93832-4", "loinc:40443-4"],
      start: "2026-12-25",
      days: "21",
    });
    await waitFor(() => expect(router.state.location.search).toEqual({}));
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
    await waitFor(() => expect((screen.getByLabelText("Was probierst du aus?") as HTMLInputElement).value).toBe(""));
  });

  it("keeps what was typed and says what the server said when it was not set up", async () => {
    outcome = { saved: false, said: [{ level: "error", text: "Bitte höchstens vier Werte wählen.", html: false }] };
    setBoot({ formal: true });
    page("/goals/experiments/");
    const title = (await screen.findByLabelText("Was probieren Sie aus?")) as HTMLInputElement;
    fireEvent.change(title, { target: { value: "Synthetic" } });
    fireEvent.click(screen.getByRole("button", { name: "Selbstversuch starten", hidden: true }));
    expect(await screen.findByText("Bitte höchstens vier Werte wählen.")).toBeTruthy();
    expect(title.value).toBe("Synthetic");
    expect((screen.getByLabelText("Tage (verglichen mit ebenso vielen Tagen davor)") as HTMLInputElement).value).toBe(
      "14",
    );
  });
});
