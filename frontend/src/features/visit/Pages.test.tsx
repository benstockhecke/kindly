import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { CardData, Report } from "./api";
import { emergencyRoute, readSearch, reportRoute } from "./route";

// Synthetic: a report in two versions with a question, and an emergency card with one contact to call.
const report: Report = {
  kind: { key: "general", title: "Allgemein", for_whom: "Für die Hausärztin" },
  kinds: [
    { key: "general", title: "Allgemein", for_whom: "Für die Hausärztin" },
    { key: "sleeplab", title: "Schlaflabor", for_whom: "Für das Schlaflabor" },
  ],
  days: 30,
  periods: [14, 30, 90, 180],
  questions: "Synthetic question?",
  suggestions: [{ key: "hrt", text: "Kommt eine Hormontherapie für mich infrage?" }],
  document:
    '<table class="print-frame"><tbody><tr><td><article class="report"><h2>Gesundheitsbericht</h2><p class="report-questions">Synthetic question?</p></article></td></tr></tbody></table>',
};
const card: CardData = {
  has_card: true,
  blood_group: "A+",
  allergies: "Penicillin",
  conditions: "",
  implants: "",
  donor: "ja",
  other: "",
  who: "Pat Synthetic · geboren 1980",
  medications: "Synthetol 50 mg (08:00)",
  supplements: "Synthetic D3 (bei Bedarf)",
  blood_groups: ["0+", "A+"],
  contacts: [
    { id: 3, name: "Synthetic Partner", phone: "0170 1", chosen: true },
    { id: 4, name: "Synthetic Friend", phone: "", chosen: false },
  ],
  source: "aus kindly, Stand 11.12.2026",
};

const calls: { method: string; url: string; body: unknown }[] = [];
let shownCard: CardData = card;

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([reportRoute(root), emergencyRoute(root)]),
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
  shownCard = card;
  setBoot({ formal: false });
  vi.stubGlobal("print", vi.fn());
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const answer =
        request.method !== "GET"
          ? { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] }
          : request.url.includes("/report")
            ? report
            : shownCard;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the report for an appointment", () => {
  it("reads the address strictly", () => {
    expect(readSearch({ for: "sleeplab", days: "90" })).toEqual({ for: "sleeplab", days: 90 });
    expect(readSearch({ for: "<x>", days: "many" })).toEqual({});
  });

  it("shows the server's document below the choices, which are not printed", async () => {
    page("/folder/report/?for=sleeplab&days=90");
    expect(await screen.findByRole("heading", { level: 2, name: "Gesundheitsbericht" })).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?kind=sleeplab&days=90");
    expect(screen.getByRole("heading", { level: 1, name: "Mitbringbogen" }).closest(".no-print")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "Gesundheitsbericht" }).closest(".no-print")).toBeNull();
    expect(screen.getByRole("link", { name: "Allgemein" }).getAttribute("aria-current")).toBe("true");
    expect(screen.getByRole("link", { name: "Schlaflabor" }).getAttribute("href")).toBe("/folder/report/?for=sleeplab");
    expect(screen.getByRole("link", { name: "90 Tage" }).getAttribute("href")).toBe(
      "/folder/report/?for=general&days=90",
    );
    expect(screen.getByRole("link", { name: "30 Tage" }).getAttribute("aria-current")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Drucken" }));
    expect(window.print).toHaveBeenCalledTimes(1);
  });

  it("keeps the person's questions and takes a suggested one over", async () => {
    page("/folder/report/");
    const field = (await screen.findByLabelText("Deine Fragen für den Termin")) as HTMLTextAreaElement;
    expect(field.value).toBe("Synthetic question?");
    fireEvent.change(field, { target: { value: "Synthetic question?\nAnd another?" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/visit/report/questions");
    expect(sent()[0]?.body).toEqual({ questions: "Synthetic question?\nAnd another?" });
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "übernehmen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.url).toContain("/api/v1/visit/report/questions/hrt");
  });
});

describe("the emergency card", () => {
  it("shows the card as printed, with the medications of the plan and whom to call", async () => {
    page("/folder/emergency/");
    expect(await screen.findByText("Pat Synthetic · geboren 1980")).toBeTruthy();
    expect(screen.getByText(/ersetzt nicht den Notfalldatensatz/)).toBeTruthy();
    expect(screen.getByText("Penicillin").tagName).toBe("DD");
    expect(screen.queryByText("Erkrankungen")).toBeNull(); // nothing entered: not on the card
    expect(screen.getByText(/Synthetol 50 mg \(08:00\)/)).toBeTruthy();
    expect(screen.getByText(/Synthetic D3 \(bei Bedarf\)/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "0170 1" }).getAttribute("href")).toBe("tel:01701");
    expect(screen.getByText("aus kindly, Stand 11.12.2026").className).toContain("print-only");
    expect(screen.queryByLabelText("Blutgruppe")).toBeNull(); // the form waits for "Change"
    fireEvent.click(screen.getByRole("button", { name: "Ändern" }));
    expect((screen.getByLabelText("Blutgruppe") as HTMLSelectElement).value).toBe("A+");
    fireEvent.change(screen.getByLabelText("Erkrankungen"), { target: { value: "Synthetic condition" } });
    fireEvent.click(screen.getByLabelText("Synthetic Friend"));
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.body).toEqual({
      blood_group: "A+",
      allergies: "Penicillin",
      conditions: "Synthetic condition",
      implants: "",
      donor: "ja",
      other: "",
      contacts: [3, 4],
    });
    await waitFor(() => expect(screen.queryByLabelText("Blutgruppe")).toBeNull());
  });

  it("starts with the form when there is no card yet", async () => {
    shownCard = { ...card, has_card: false, blood_group: "", allergies: "", donor: "", contacts: [] };
    setBoot({ formal: true });
    page("/folder/emergency/");
    expect(await screen.findByLabelText("Blutgruppe")).toBeTruthy();
    expect(screen.queryByText("Notfallinformationen")).toBeNull();
    expect(screen.getByText("Ihr Adressbuch ist leer.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Adressbuch" }).getAttribute("href")).toBe("/contacts/");
  });
});
