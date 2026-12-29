import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Modules, Package } from "./api";
import { modulesRoute, readModules } from "./route";

// Synthetic: one package that is on, one that needs the note about urges, the single modules of one area.
const card = (key: string, name: string, more: Partial<Package> = {}): Package => ({
  key,
  name,
  icon: "moon",
  for_whom: "für alle, die besser schlafen wollen",
  description: "Schlaf verstehen.",
  active: false,
  complete: false,
  question: "",
  count_on: 0,
  count: 2,
  consent: false,
  modules: [
    { key: "sleep", name: "Schlaf", on: false, sources: ["Demo"] },
    { key: "diary", name: "Tagebuch", on: true, sources: [] },
  ],
  ...more,
});
const base: Modules = {
  tab: "packages",
  missing: null,
  recommended: [],
  sources: ["Demo"],
  from_sources: [{ key: "sleep", name: "Schlaf", on: false, sources: ["Demo"] }],
  connect: "/sources/",
  first_time: false,
  asked: false,
  chosen: [],
  age: "",
  concerns: [
    { key: "sleep", label: "Schlecht schlafen" },
    { key: "stress", label: "Stress" },
  ],
  ages: [
    { key: "young", label: "unter 40" },
    { key: "middle", label: "40 bis 60" },
  ],
  suggested: [],
  loose: [
    card("sleepcare", "Besser schlafen", {
      active: true,
      count_on: 1,
      question: "Ausschalten: Schlaf? Deine Daten bleiben.",
    }),
  ],
  groups: [
    { name: "Seele", icon: "heart", on: 0, open: false, packages: [card("tension", "Anspannung", { consent: true })] },
  ],
  areas: [
    {
      name: "Körper",
      icon: "activity",
      on: 1,
      modules: [
        {
          key: "sleep",
          name: "Schlaf",
          icon: "moon",
          description: "Nächte und Phasen.",
          on: false,
          sources: ["Demo"],
          advanced: false,
          packages: "Besser schlafen",
        },
        {
          key: "diary",
          name: "Tagebuch",
          icon: "book",
          description: "Wie es dir geht.",
          on: true,
          sources: [],
          advanced: true,
          packages: "",
        },
      ],
    },
  ],
  highlight: "",
  consent_needed: true,
  consent_text: "Diese Funktion fragt nach Drang.",
};
const calls: { method: string; search: string; body: unknown }[] = [];
let shown: Modules = base;
const assign = vi.fn();

function show(path: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([modulesRoute(root)]),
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
const sent = () =>
  calls.filter((call) => call.method === "POST").map((call) => (call.body as { values: unknown }).values);

beforeEach(() => {
  calls.length = 0;
  shown = base;
  assign.mockClear();
  setBoot({ formal: false, brand: "kindly", frame: "modules" });
  vi.stubGlobal("location", { ...window.location, origin: window.location.origin, assign });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, search: new URL(request.url).search, body: text ? JSON.parse(text) : null });
      const answer = request.method === "GET" ? shown : { next: "/settings/modules/?package=sleepcare#p-sleepcare" };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("modules and packages", () => {
  it("switches one building block of a package and loads the page again where the server says", async () => {
    show("/settings/modules/");
    const sleep = (await screen.findByRole("heading", { name: /Besser schlafen/ })).closest("article") as HTMLElement;
    expect(within(sleep).getByText(/eingeschaltet · 1 von 2 Funktionen an/)).toBeTruthy();
    const block = within(sleep).getByRole("button", { name: /Schlaf/ });
    expect(block.getAttribute("aria-pressed")).toBe("false");
    expect(within(block).getByText("Daten aus deinen Datenquellen: Demo")).toBeTruthy(); // what the plug mark says
    fireEvent.click(block);
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/settings/modules/?package=sleepcare#p-sleepcare"));
    expect(sent()).toEqual([{ action: "toggle", package: "sleepcare", module: "sleep" }]);
  });

  it("asks before a package goes off, in the server's words, and never ticks the note about urges", async () => {
    show("/settings/modules/");
    fireEvent.click(await screen.findByRole("button", { name: "Ausschalten: Besser schlafen" }));
    expect(screen.getByText(/Ausschalten: Schlaf\? Deine Daten bleiben\./)).toBeTruthy();
    expect(sent()).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "Ja, ausschalten" }));
    await waitFor(() => expect(sent()).toEqual([{ action: "package_off", package: "sleepcare" }]));
    expect((screen.getByRole("button", { name: "Ja, ausschalten" }) as HTMLButtonElement).disabled).toBe(true); // the page is loaded again
  });

  it("never ticks the note about urges for the person", async () => {
    show("/settings/modules/");
    const tension = (await screen.findByRole("heading", { name: /Anspannung/ })).closest("article") as HTMLElement;
    const note = within(tension).getByLabelText("Ich habe den Hinweis zum Drang gelesen.") as HTMLInputElement;
    expect(note.checked).toBe(false);
    fireEvent.click(note);
    fireEvent.click(within(tension).getByRole("button", { name: "Einschalten: Anspannung" }));
    await waitFor(() => expect(sent()[0]).toEqual({ action: "package", package: "tension", consent: true }));
  });

  it("asks what occupies the person and puts the answer into the address", async () => {
    const router = show("/settings/modules/");
    fireEvent.click(await screen.findByLabelText("Schlecht schlafen"));
    fireEvent.click(screen.getByLabelText("40 bis 60"));
    shown = { ...base, asked: true, chosen: ["sleep"], age: "middle", suggested: [card("checkups", "Vorsorge")] };
    fireEvent.click(screen.getByRole("link", { name: "Themen vorschlagen" }));
    await waitFor(() => expect(router.state.location.search).toEqual({ concern: ["sleep"], age: "middle" }));
    expect(await screen.findByText("Unser Vorschlag:")).toBeTruthy();
    expect(calls.at(-1)?.search).toContain("concern=sleep");
    expect(calls.at(-1)?.search).toContain("age=middle");
  });

  it("saves the single modules, and switches on a module another page needs", async () => {
    shown = {
      ...base,
      tab: "modules",
      missing: { key: "skills", name: "Skills", description: "Was hilft bei Anspannung.", icon: "wind", consent: true },
    };
    show("/settings/modules/?tab=modules&missing=skills");
    expect(await screen.findByText("„Skills“ ist ausgeschaltet.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Einzelne Funktionen" }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("link", { name: "Themen" }).getAttribute("aria-current")).toBeNull();
    expect(screen.getByText("für die ausführliche Ansicht")).toBeTruthy();
    fireEvent.click(screen.getByLabelText(/^Schlaf/));
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent()[0]).toEqual({ action: "save", module: ["diary", "sleep"], consent: false }));
  });

  it("switches on a module another page needs; without the note the server sends the person back", async () => {
    shown = {
      ...base,
      missing: { key: "skills", name: "Skills", description: "Was hilft bei Anspannung.", icon: "wind", consent: true },
    };
    show("/settings/modules/?missing=skills");
    fireEvent.click(await screen.findByRole("button", { name: "Jetzt einschalten" }));
    await waitFor(() => expect(sent()[0]).toEqual({ action: "on", module: "skills", consent: false }));
  });

  it("reads the page's address", () => {
    expect(readModules({ tab: "modules", package: "sleep", missing: "skills" })).toEqual({
      tab: "modules",
      package: "sleep",
      missing: "skills",
    });
    expect(readModules({ concern: "stress", age: "" })).toEqual({ concern: ["stress"], age: "" });
    expect(readModules({ tab: "x", concern: [1, "sleep"] })).toEqual({ concern: ["sleep"] });
  });
});
