import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Question, Source, Sources } from "./api";
import { sourceRoutes } from "./route";

// Synthetic: one connected source with a problem, one available; the question before connecting.
const head = {
  source: "demo",
  name: "Demo",
  summary: "Synthetische Messwerte",
  logo: "",
  icon: "plug",
  status: "failing",
  status_text: "Abruf gestört",
};
const sources: Sources = {
  connected: [{ ...head, href: "/sources/demo/", lines: ["Letzter Abruf: 12.12.2026 08:00", "2 von 3 Datenarten an"] }],
  available: [
    {
      ...head,
      source: "cpap",
      name: "CPAP",
      status: "available",
      status_text: "Nicht verbunden",
      href: "/sources/cpap/",
      lines: ["Per Datei-Upload"],
    },
  ],
  order: "/values/source-order/",
};
const source: Source = {
  ...head,
  connected: true,
  file_source: false,
  writes: false,
  problems:
    '<div class="callout callout--problem" role="status"><p><strong>Abruf scheitert für: Schlaf</strong></p></div>',
  intro: "",
  kept_data: "",
  connection: "<p>Wird alle 2 Stunden abgerufen.</p>",
  actions: [
    { kind: "sync", label: "Jetzt abrufen", href: "", main: true },
    { kind: "link", label: "Schlüssel ändern", href: "/sources/demo/connect/", main: false },
    { kind: "link", label: "Trennen", href: "/sources/demo/disconnect/", main: false },
  ],
  written: "",
  tasks: {
    intro: "<p>Der Assistent kann Aufgaben vorschlagen.</p>",
    word: "projekt",
    choices: [{ id: "p1", name: "Privat" }],
    chosen: "",
    created: "",
  },
  write_settings: [
    {
      key: "project",
      label: "Projekt",
      kind: "choice",
      parent: "",
      help: "",
      value: "p1",
      choices: [
        { value: "", label: "Nicht gewählt", parent: "" },
        { value: "p1", label: "Privat", parent: "" },
        { value: "p2", label: "Gesundheit", parent: "" },
      ],
    },
    {
      key: "section",
      label: "Abschnitt",
      kind: "choice",
      parent: "project",
      help: "",
      value: "",
      choices: [
        { value: "", label: "Kein Abschnitt", parent: "" },
        { value: "s1", label: "Einkaufen", parent: "p1" },
        { value: "s2", label: "Arzt", parent: "p2" },
      ],
    },
    {
      key: "at",
      label: "Uhrzeit am Fälligkeitstag",
      kind: "time",
      parent: "",
      help: "Leer: ganztägig.",
      value: "",
      choices: [],
    },
  ],
  latest: "<table><tbody><tr><td>Ruhepuls</td></tr></tbody></table>",
  devices: "",
  device_add: "",
  counts: "",
  states: "<table><tbody><tr><td>Schlaf</td></tr></tbody></table>",
  choices: [
    {
      name: "sleep",
      label: "Schlaf",
      description: "Schlafdauer und Phasen.",
      on: true,
      mapped: true,
      needs: "",
      stored: "120 Datensätze gespeichert",
      delete: "",
    },
    {
      name: "notes",
      label: "Notizen",
      description: "Freitext.",
      on: false,
      mapped: false,
      needs: "Braucht: Schlaf.",
      stored: "3 Datensätze gespeichert",
      delete: "/sources/demo/data-types/notes/delete/",
    },
  ],
  runs: '<ul class="run-list"><li>12.12.2026 08:00 · Abruf · fehlgeschlagen</li></ul>',
};
const question: Question = {
  title: "Demo verbinden",
  intro: "<p>Der Schlüssel wird sofort verschlüsselt.</p>",
  form: {
    errors: [],
    fields: [
      {
        name: "credential_key",
        label: "Schlüssel",
        kind: "password",
        required: true,
        help: "",
        choices: [],
        value: "",
        values: [],
        errors: [],
        max_length: 4000,
      },
      {
        name: "initial_depth_days",
        label: "Erster Import reicht zurück",
        kind: "select",
        required: true,
        help: "",
        choices: [
          { value: "90", label: "3 Monate" },
          { value: "365", label: "12 Monate" },
        ],
        value: "365",
        values: [],
        errors: [],
      },
    ],
  },
  submit: "Speichern und prüfen",
};
const calls: { method: string; url: string; search: string; body: unknown }[] = [];
let answered: { page: Question | null; next: string; said: { level: string; text: string; html: boolean }[] };
let asked: { page: Question | null; next: string; said: never[] };
const assign = vi.fn();

function show(path: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren(sourceRoutes(root)),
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
const sent = (path: string) => calls.filter((call) => call.method !== "GET" && call.url.endsWith(path));

beforeEach(() => {
  calls.length = 0;
  assign.mockClear();
  asked = { page: question, next: "", said: [] };
  answered = {
    page: null,
    next: "/sources/demo/",
    said: [{ level: "success", text: "Der Schlüssel wurde gespeichert. Er wird jetzt geprüft.", html: false }],
  };
  setBoot({ formal: false, brand: "kindly", frame: "sources" });
  vi.stubGlobal("location", { ...window.location, origin: window.location.origin, assign });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      const url = new URL(request.url);
      const path = url.pathname;
      calls.push({ method: request.method, url: path, search: url.search, body: text ? JSON.parse(text) : null });
      const done = { saved: true, said: [{ level: "info", text: "Der Abruf startet gleich.", html: false }] };
      let found: unknown = sources;
      if (path.includes("/ask/")) found = request.method === "GET" ? asked : answered;
      else if (request.method !== "GET") found = done;
      else if (path.endsWith("/sources/demo")) found = source;
      return new Response(JSON.stringify(found), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the data sources", () => {
  it("list what is connected with its status in words, and what else there is", async () => {
    const router = show("/sources/");
    expect(await screen.findByText("Abruf gestört")).toBeTruthy();
    expect(screen.getByText("2 von 3 Datenarten an")).toBeTruthy();
    expect(screen.getByText("Per Datei-Upload")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Welche Datenquelle zählt/ }).getAttribute("href")).toBe(
      "/values/source-order/",
    );
    fireEvent.click(screen.getByText("Demo"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/sources/demo/"));
    expect(await screen.findByText("Abruf scheitert für: Schlaf")).toBeTruthy(); // the server's words
  });

  it("show one source: fetch now, choose the data types, say where tasks go", async () => {
    show("/sources/demo/");
    fireEvent.click(await screen.findByRole("button", { name: "Jetzt abrufen" }));
    await waitFor(() => expect(sent("/demo/sync").length).toBe(1));
    expect(await screen.findByText("Der Abruf startet gleich.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Schlüssel ändern" }).getAttribute("href")).toBe("/sources/demo/connect/");
    expect(screen.getByText("Wird gespeichert, aber noch nicht ausgewertet.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Löschen" }).getAttribute("href")).toBe(
      "/sources/demo/data-types/notes/delete/",
    );
    fireEvent.click(screen.getByLabelText("Notizen"));
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern" })[1] as HTMLElement);
    await waitFor(() => expect(sent("/demo/data-types")[0]?.body).toEqual({ on: ["sleep", "notes"] }));
    // where and how kindly writes there (ADR-0170): one form; a section only under its project
    const section = screen.getByLabelText("Abschnitt") as HTMLSelectElement;
    expect([...section.options].map((o) => o.text)).toEqual(["Kein Abschnitt", "Einkaufen"]);
    fireEvent.change(screen.getByLabelText("Projekt"), { target: { value: "p2" } });
    expect([...section.options].map((o) => o.text)).toEqual(["Kein Abschnitt", "Arzt"]);
    expect(section.value).toBe(""); // "no section" fits any project
    fireEvent.change(section, { target: { value: "s2" } });
    fireEvent.change(screen.getByLabelText("Projekt"), { target: { value: "p1" } });
    expect(section.value).toBe("s1"); // a section of another project: the first one under the new project
    fireEvent.change(screen.getByLabelText("Projekt"), { target: { value: "p2" } });
    fireEvent.change(screen.getByLabelText("Uhrzeit am Fälligkeitstag"), { target: { value: "18:30" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern" })[0] as HTMLElement);
    await waitFor(() =>
      expect(sent("/demo/write-settings")[0]?.body).toEqual({ values: { project: "p2", section: "s2", at: "18:30" } }),
    );
  });

  it("ask before connecting: the server's explanation and fields, a key never shown again, then on to the source", async () => {
    const router = show("/sources/demo/");
    fireEvent.click(await screen.findByRole("link", { name: "Schlüssel ändern" })); // a link of this frame: no page load
    await waitFor(() => expect(router.state.location.pathname).toBe("/sources/demo/connect/"));
    expect(await screen.findByRole("heading", { name: "Demo verbinden" })).toBeTruthy();
    expect(screen.getByText("Der Schlüssel wird sofort verschlüsselt.")).toBeTruthy();
    const key = screen.getByLabelText("Schlüssel") as HTMLInputElement;
    expect(key.type).toBe("password");
    fireEvent.change(key, { target: { value: "synthetic-key" } });
    answered = {
      page: { ...question, form: { ...question.form, errors: ["Der Schlüssel wurde abgelehnt."] } },
      next: "",
      said: [],
    };
    fireEvent.click(screen.getByRole("button", { name: "Speichern und prüfen" }));
    expect(await screen.findByText("Der Schlüssel wurde abgelehnt.")).toBeTruthy();
    expect(sent("/ask/connect")[0]?.body).toEqual({
      values: { credential_key: "synthetic-key", initial_depth_days: "365" },
    });
    answered = {
      page: null,
      next: "/sources/demo/",
      said: [{ level: "success", text: "Der Schlüssel wurde gespeichert. Er wird jetzt geprüft.", html: false }],
    };
    fireEvent.click(screen.getByRole("button", { name: "Speichern und prüfen" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/sources/demo/"));
    expect(await screen.findByText("Der Schlüssel wurde gespeichert. Er wird jetzt geprüft.")).toBeTruthy(); // said once
    expect(window.localStorage.length + window.sessionStorage.length).toBe(0); // nothing of it is kept
  });

  it("goes to the source's own consent page by loading it, and names the item a question is about", async () => {
    answered = { page: null, next: "https://consent.example/authorize?state=abc", said: [] };
    show("/sources/demo/data-types/notes/delete/");
    fireEvent.change(await screen.findByLabelText("Schlüssel"), { target: { value: "synthetic-key" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern und prüfen" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("https://consent.example/authorize?state=abc"));
    expect(calls.find((call) => call.url.endsWith("/ask/delete-type"))?.search).toBe("?item=notes");
  });

  it("goes on at once where there is nothing to ask", async () => {
    asked = { page: null, next: "/sources/cpap/upload/", said: [] }; // a file source: uploading is a page of the server
    show("/sources/cpap/connect/");
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/sources/cpap/upload/"));
  });
});
