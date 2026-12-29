import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Questionnaire, Questionnaires, Result } from "./api";
import { questionnaireResultRoute, questionnaireRoute, questionnairesRoute } from "./route";

// Synthetic: one questionnaire filled in twice, one never; a form with a choice and a number of days.
const list: Questionnaires = {
  rows: [
    { key: "phq9", title: "Stimmung (PHQ-9)", last: { day: "2026-12-03", score: 7, band: "leicht" }, every: 14 },
    { key: "midas", title: "Kopfschmerz (MIDAS)", last: null, every: null },
  ],
  intervals: [7, 14, 30],
};
const form: Questionnaire = {
  key: "midas",
  name: "MIDAS",
  title: "Kopfschmerz (MIDAS)",
  intro: "In den letzten drei Monaten:",
  citation: "Stewart et al. 2001",
  items: [
    { key: "1", text: "An wie vielen Tagen nicht gearbeitet?", days: 90, options: [] },
    {
      key: "2",
      text: "Wie stark?",
      days: null,
      options: [
        { value: 0, label: "gar nicht" },
        { value: 1, label: "etwas" },
      ],
    },
  ],
};
const result: Result = {
  key: "phq9",
  title: "Stimmung (PHQ-9)",
  maximum: 27,
  unit: "",
  citation: "Kroenke et al. 2001",
  latest: { day: "2026-12-03", score: 7, band: "leicht" },
  change: "Deutlich weniger Beschwerden als beim letzten Mal (-5 Punkte).",
  bands: true,
  history: [
    { day: "2026-12-03", score: 7, band: "leicht" },
    { day: "2026-11-19", score: 12, band: "mittel" },
  ],
  answers: [{ text: "Wenig Interesse", answer: "an einzelnen Tagen" }],
  help: '<aside class="help-line">Telefonseelsorge <a href="tel:08001110111">0800 111 0 111</a></aside>',
  printed: "Pat Synthetic · aus kindly, Stand 03.12.2026",
};

const calls: { method: string; url: string; body: unknown }[] = [];
let outcome: unknown = { saved: true, said: [] };
let shown: Result = result;

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([questionnairesRoute(root), questionnaireRoute(root), questionnaireResultRoute(root)]),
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
  outcome = { saved: true, said: [] };
  shown = result;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const path = new URL(request.url).pathname;
      const answer =
        request.method !== "GET"
          ? outcome
          : path.endsWith("/result")
            ? shown
            : path.endsWith("/questionnaires")
              ? list
              : form;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the questionnaires", () => {
  it("lists them with the last score and sets a reminder", async () => {
    page("/questionnaires/");
    expect(await screen.findByText(/Zuletzt am 03\.12\.2026: 7 Punkte \(leicht\)\./)).toBeTruthy();
    expect(screen.getByText("Noch nicht ausgefüllt.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Verlauf" }).getAttribute("href")).toBe("/questionnaires/phq9/result/");
    expect(screen.getAllByRole("link", { name: "Ausfüllen" })[1]?.getAttribute("href")).toBe("/questionnaires/midas/");
    const every = screen.getByLabelText("Erinnern: Stimmung (PHQ-9)") as HTMLSelectElement;
    expect(every.value).toBe("14");
    fireEvent.change(every, { target: { value: "" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern" })[0] as HTMLElement);
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.url).toContain("/api/v1/questionnaires/phq9/reminder");
    expect(sent()[0]?.body).toEqual({ every: null });
  });

  it("sends the answers and goes on to the result without loading a page", async () => {
    const router = page("/questionnaires/midas/");
    expect(await screen.findByText("1. An wie vielen Tagen nicht gearbeitet?")).toBeTruthy();
    const days = screen.getByRole("spinbutton") as HTMLInputElement;
    expect(days.max).toBe("90");
    fireEvent.change(days, { target: { value: "3" } });
    fireEvent.click(screen.getByLabelText("etwas"));
    fireEvent.click(screen.getByRole("button", { name: "Fertig" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toMatch(/\/api\/v1\/questionnaires\/midas$/);
    expect(sent()[0]?.body).toEqual({ answers: { "1": "3", "2": "1" } });
    await waitFor(() => expect(router.state.location.pathname).toBe("/questionnaires/midas/result/"));
  });

  it("stays on the form and says what the server said when an answer is missing", async () => {
    outcome = { saved: false, said: [{ level: "error", text: "Bitte jede Frage beantworten.", html: false }] };
    const router = page("/questionnaires/midas/");
    await screen.findByText("2. Wie stark?");
    fireEvent.submit(document.querySelector("form.questionnaire") as HTMLFormElement);
    expect(await screen.findByText("Bitte jede Frage beantworten.")).toBeTruthy();
    expect(router.state.location.pathname).toBe("/questionnaires/midas/");
  });

  it("shows the result with the server's words, the line to help, the course and the last answers", async () => {
    page("/questionnaires/phq9/result/");
    expect(await screen.findByText("Deutlich weniger Beschwerden als beim letzten Mal (-5 Punkte).")).toBeTruthy();
    expect(document.querySelector(".q-score")?.textContent).toBe("7 / 27 Punkte · leicht");
    expect(screen.getByRole("link", { name: "0800 111 0 111" }).getAttribute("href")).toBe("tel:08001110111");
    expect(screen.getByText(/Ein Fragebogen ist keine Diagnose\. Er zeigt, wie es dir/)).toBeTruthy();
    expect(screen.getAllByRole("row").length).toBe(3);
    expect(screen.getByRole("columnheader", { name: "Bereich" })).toBeTruthy();
    expect(screen.getByText("an einzelnen Tagen")).toBeTruthy();
    expect(screen.getByText("Pat Synthetic · aus kindly, Stand 03.12.2026").className).toBe("print-only");
    expect(screen.getByRole("link", { name: "Erneut ausfüllen" }).getAttribute("href")).toBe("/questionnaires/phq9/");
    expect(screen.getByRole("link", { name: "← Fragebögen" }).getAttribute("aria-current")).toBeNull();
  });

  it("says so when it was never filled in, and shows neither help nor a range that is not there", async () => {
    shown = { ...result, latest: null, change: "", bands: false, history: [], answers: [], help: "", printed: "" };
    page("/questionnaires/phq9/result/");
    expect(await screen.findByText("Noch nicht ausgefüllt.")).toBeTruthy();
    expect(document.querySelector(".help-line")).toBeNull();
    expect(screen.queryByRole("table")).toBeNull();
  });
});
