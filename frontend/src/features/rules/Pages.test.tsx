import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import { LinkingPage } from "./LinkingPage";
import { labEditRoute, labNewRoute, labRoute } from "./route";
import { SourceOrderPage } from "./SourceOrderPage";

interface Call {
  method: string;
  url: string;
  body: unknown;
}
const calls: Call[] = [];
let served: unknown = {};
let outcome: unknown = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };

function show(page: ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{page}</QueryClientProvider>);
}
const sent = () => calls.filter((call) => call.method !== "GET");

/** The laboratory pages in their frame: list, new and change, with the app's links between them. */
function showLab(path: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([labRoute(root), labNewRoute(root), labEditRoute(root)]),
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

beforeEach(() => {
  calls.length = 0;
  outcome = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const body = ["POST", "PUT"].includes(request.method) ? await request.clone().json() : null;
      calls.push({ method: request.method, url: request.url, body });
      const answer = request.method === "GET" ? served : outcome;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("laboratory values", () => {
  const rows = [
    {
      id: 4,
      day: "2026-12-01",
      name: "HbA1c",
      history: "/values/value/loinc:4548-4/",
      entered: "5,6 %",
      flag: "",
      reference: "< 5,7 %",
      edit: "/values/lab/4/",
    },
    {
      id: 5,
      day: "2026-11-02",
      name: "Ferritin",
      history: "/values/value/loinc:2276-4/",
      entered: "18 µg/l",
      flag: "low",
      reference: "",
      edit: "/values/lab/5/",
    },
  ];

  it("lists the values as entered, with a neutral mark against the report's own range", async () => {
    served = { rows, new: "/values/lab/new/" };
    showLab("/values/lab/");
    expect(await screen.findByRole("link", { name: "HbA1c" })).toBeTruthy();
    const cells = [...document.querySelectorAll("tbody tr")].map((row) => [...row.children].map((c) => c.textContent));
    expect(cells[0]?.slice(0, 4)).toEqual(["01.12.2026", "HbA1c", "5,6 %", "< 5,7 %"]);
    expect(cells[1]?.slice(0, 4)).toEqual(["02.11.2026", "Ferritin", "18 µg/l unter dem Bereich", "–"]);
    expect(screen.getByRole("link", { name: "Wert eintragen" }).getAttribute("href")).toBe("/values/lab/new/");
    expect(screen.getAllByRole("link", { name: "Ändern" })[0]?.getAttribute("href")).toBe("/values/lab/4/");
  });

  it("entering: first which value, found by a search, then its form; saved, the list says so", async () => {
    const form = {
      code: "loinc:4548-4",
      name: "HbA1c",
      units: [
        { value: "%", label: "%" },
        { value: "mmol/mol", label: "mmol/mol" },
      ],
      stored_as: "%",
      changing: false,
      values: {
        value: "",
        unit: "%",
        sampled_on: "2026-12-11",
        sampled_time: "",
        reference_low: "",
        reference_high: "",
        lab: "",
      },
    };
    const choices = {
      groups: [
        { name: "Blutzucker", concepts: [{ code: "loinc:4548-4", name: "HbA1c", unit: "%" }] },
        { name: "Blutfette", concepts: [{ code: "loinc:2093-3", name: "Gesamtcholesterin", unit: "mg/dl" }] },
      ],
    };
    outcome = { saved: true, said: [{ level: "success", text: "Der Wert ist gespeichert.", html: false }], errors: {} };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        const body = ["POST", "PUT"].includes(request.method) ? await request.clone().json() : null;
        calls.push({ method: request.method, url: request.url, body });
        const answer =
          request.method !== "GET"
            ? outcome
            : request.url.includes("lab-choices")
              ? choices
              : request.url.includes("lab-form")
                ? form
                : { rows, new: "/values/lab/new/" };
        return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
      }),
    );
    const router = showLab("/values/lab/new/");
    expect(await screen.findByRole("heading", { level: 1, name: "Welcher Wert?" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "← Laborwerte" }).hasAttribute("aria-current")).toBe(false); // a way back
    fireEvent.change(await screen.findByRole("searchbox", { name: "Wert suchen" }), { target: { value: "hba" } });
    expect(screen.queryByText("Gesamtcholesterin")).toBeNull();
    fireEvent.click(await screen.findByRole("button", { name: "HbA1c" }));
    expect(await screen.findByRole("heading", { level: 1, name: "HbA1c" })).toBeTruthy();
    expect(calls.some((call) => call.url.includes("lab-form?concept=loinc%3A4548-4"))).toBe(true);
    expect(screen.getByText(/speichert den Wert umgerechnet in %/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Wert"), { target: { value: "5,6" } });
    fireEvent.change(screen.getByLabelText("Referenzbereich bis"), { target: { value: "5,7" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("POST");
    expect(sent()[0]?.url).toContain("/api/v1/health/lab?concept=loinc%3A4548-4");
    expect(sent()[0]?.body).toMatchObject({ value: "5,6", unit: "%", sampled_on: "2026-12-11", reference_high: "5,7" });
    await waitFor(() => expect(router.state.location.pathname).toBe("/values/lab/")); // back to the list, no page load
    expect(await screen.findByText("Der Wert ist gespeichert.")).toBeTruthy();
  });

  it("changing: the form starts with what was entered and says per field what is wrong", async () => {
    const form = {
      code: "loinc:4548-4",
      name: "HbA1c",
      units: [{ value: "%", label: "%" }],
      stored_as: "",
      changing: true,
      values: {
        value: "5,6",
        unit: "%",
        sampled_on: "2026-12-01",
        sampled_time: "07:15",
        reference_low: "",
        reference_high: "5,7",
        lab: "Labor Nord",
      },
    };
    served = form;
    outcome = {
      saved: false,
      said: [],
      errors: { reference_high: ["Das obere Ende darf nicht unter dem unteren liegen."] },
    };
    const router = showLab("/values/lab/4/");
    expect(((await screen.findByLabelText("Wert")) as HTMLInputElement).value).toBe("5,6");
    expect(calls[0]?.url).toContain("lab-form?record=4");
    expect((screen.getByLabelText("Labor oder Praxis (optional)") as HTMLInputElement).value).toBe("Labor Nord");
    fireEvent.change(screen.getByLabelText("Referenzbereich von"), { target: { value: "9" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Das obere Ende darf nicht unter dem unteren liegen.");
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.url).toContain("/api/v1/health/lab/4");
    expect(router.state.location.pathname).toBe("/values/lab/4/"); // stays on the form
    expect((screen.getByLabelText("Referenzbereich von") as HTMLInputElement).value).toBe("9");
  });

  it("deletes a value and shows what the server says", async () => {
    served = { rows, new: "/n/" };
    outcome = { saved: true, said: [{ level: "success", text: "Der Wert wurde gelöscht.", html: false }] };
    showLab("/values/lab/");
    fireEvent.click(await screen.findByRole("button", { name: "Ferritin vom 02.11.2026 löschen" }));
    expect(await screen.findByText("Der Wert wurde gelöscht.")).toBeTruthy();
    expect(sent()[0]?.method).toBe("DELETE");
    expect(sent()[0]?.url).toContain("/api/v1/health/lab/5");
    await waitFor(() => expect(calls.filter((call) => call.method === "GET").length).toBe(2));
  });

  it("says so when there are none", async () => {
    served = { rows: [], new: "/n/" };
    showLab("/values/lab/");
    expect(await screen.findByText("Noch keine Laborwerte.")).toBeTruthy();
  });
});

describe("the order of the sources", () => {
  const areas = [
    {
      key: "training",
      name: "Training",
      own: true,
      sources: [
        { key: "hevy", label: "Hevy", kind: "App" },
        { key: "garmin", label: "Garmin", kind: "Uhr oder Armband" },
      ],
      against: [{ first: "Hevy", first_kind: "App", second: "Garmin", second_kind: "Uhr oder Armband" }],
    },
  ];

  it("shows the order per area and where it goes against the basic rule", async () => {
    served = { areas, back: "/values/" };
    show(<SourceOrderPage />);
    expect(await screen.findByText("Deine Reihenfolge:")).toBeTruthy();
    expect(screen.getByText(/Hevy \(App\) steht vor Garmin \(Uhr oder Armband\)/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Hevy weiter nach oben" })).toBeNull(); // the first cannot go up
    expect(screen.getByRole("button", { name: "Hevy weiter nach unten" }).textContent).toBe("↓ nach unten");
    expect(screen.getByRole("link", { name: "← Meine Werte" }).getAttribute("href")).toBe("/values/");
  });

  it("moves a source and puts an area back to the basic rule", async () => {
    served = { areas, back: "/values/" };
    outcome = {
      saved: true,
      said: [{ level: "success", text: "Gespeichert. Deine Werte werden neu berechnet.", html: false }],
    };
    show(<SourceOrderPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Garmin weiter nach oben" }));
    expect(await screen.findByText(/werden neu berechnet/)).toBeTruthy();
    expect(sent()[0]?.body).toEqual({ area: "training", source: "garmin", move: "up" });
    fireEvent.click(screen.getByRole("button", { name: "Zurück zur Grundregel" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.body).toEqual({ area: "training", source: "", move: "reset" });
  });

  it("says so when no two sources measure the same", async () => {
    setBoot({ formal: true });
    served = { areas: [], back: "/values/" };
    show(<SourceOrderPage />);
    expect(await screen.findByText(/Keine zwei Ihrer Datenquellen messen denselben Wert/)).toBeTruthy();
  });
});

describe("linking", () => {
  const sections = [
    {
      kind: "sleep",
      label: "Schlaf",
      default: "window",
      options: [
        {
          key: "window",
          name: "Zeitfenster",
          description: "Was im selben Fenster liegt, gehört zusammen.",
          version: 1,
          reference: "https://example.org/idea",
          selected: true,
          params: [{ name: "gap", label: "Abstand", unit: "Minuten", minimum: 0, maximum: 240, value: 60 }],
        },
        {
          key: "none",
          name: "Nicht verknüpfen",
          description: "Jede Aufzeichnung für sich.",
          version: 1,
          reference: "",
          selected: false,
          params: [],
        },
      ],
    },
  ];

  it("shows the methods of a kind with the chosen one and its numbers", async () => {
    served = { sections, back: "/values/" };
    show(<LinkingPage />);
    const chosen = (await screen.findByRole("radio", { name: /Zeitfenster \(Voreinstellung\)/ })) as HTMLInputElement;
    expect(chosen.checked).toBe(true);
    expect((screen.getByLabelText(/Abstand \(Zeitfenster\)/) as HTMLInputElement).value).toBe("60");
    expect(screen.getByRole("link", { name: "Woher die Idee stammt" }).getAttribute("href")).toBe(
      "https://example.org/idea",
    );
  });

  it("stores the chosen method with its numbers and shows what the server says", async () => {
    served = { sections, back: "/values/" };
    show(<LinkingPage />);
    fireEvent.change(await screen.findByLabelText(/Abstand \(Zeitfenster\)/), { target: { value: "30" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.url).toContain("/api/v1/health/linking/sleep");
    expect(sent()[0]?.body).toEqual({ method: "window", params: { gap: 30 } });
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
  });

  it("sends no numbers for a method without any, and shows a refusal", async () => {
    served = { sections, back: "/values/" };
    outcome = {
      saved: false,
      said: [{ level: "error", text: "Abstand muss eine ganze Zahl von 0 bis 240 sein.", html: false }],
    };
    show(<LinkingPage />);
    const section = within(
      (await screen.findByRole("heading", { level: 2, name: "Schlaf" })).closest("section") as HTMLElement,
    );
    fireEvent.click(section.getByRole("radio", { name: /Nicht verknüpfen/ }));
    fireEvent.click(section.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ method: "none", params: {} });
    expect((await screen.findByRole("alert")).textContent).toContain("ganze Zahl von 0 bis 240");
  });
});
