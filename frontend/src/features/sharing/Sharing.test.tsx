import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { FieldShape } from "../../ui/ServerForm";
import type { Asked, Card, EditShare, NewShare, Shares } from "./api";
import { readNew, sharingRoutes } from "./route";

// Synthetic: one active share with a request for a focus, one ended; the form of a new share for a doctor.
const card: Card = {
  id: 4,
  label: "Dr. Synthetic",
  role: "Ärztin oder Arzt",
  kind: "account",
  state: "active",
  who: "Dr. Anna Synthetic",
  who_note: "Ärztin, Praxis am Park",
  areas: [{ short: "Schlaf", long: "Schlaf und Atemtherapie", limited: true }],
  paused: ["Labor"],
  sees: "Werte, Verläufe",
  may: "Termine vorschlagen",
  team: ["Dr. Bo Synthetic"],
  until: "bis du sie beendest",
  focus: "2 vereinbarte Werte",
  last_looked: "11.12.2026 09:30",
  asked: true,
};
const shares: Shares = {
  active: [card],
  ended: [
    {
      ...card,
      id: 5,
      label: "Trainer",
      state: "ended",
      asked: false,
      team: [],
      until: "beendet am 01.12.2026",
      who: "",
      who_note: "",
    },
  ],
  asked: [{ id: 4, name: "Dr. Anna Synthetic" }],
  received: "1 Person teilt mit dir",
  care: "/care/",
  may_label: "Darf",
};
const field = (name: string, kind: string, label: string, more: Partial<FieldShape> = {}): FieldShape => ({
  name,
  label,
  kind,
  required: false,
  help: "",
  choices: [],
  value: "",
  values: [],
  errors: [],
  ...more,
});
const choices = (...pairs: [string, string][]) => pairs.map(([value, label]) => ({ value, label }));
const form = (errors: Partial<Record<string, string[]>> = {}): NewShare => ({
  role: "doctor",
  role_name: "Ärztin oder Arzt",
  form: {
    errors: errors[""] ?? [],
    fields: [
      field("role", "select", "Beziehung", { value: "doctor", choices: choices(["doctor", "Ärztin oder Arzt"]) }),
      field("kind", "radio", "Wie", {
        value: "account",
        choices: choices(["account", "Einladung an ein Konto"], ["link", "Link mit Zugangscode"]),
      }),
      field("label", "text", "Für wen", { required: true, max_length: 100 }),
      field("official_name", "text", "Dein voller Name", { value: "Pat Synthetic", help: "Vor- und Nachname." }),
      field("email", "email", "Ihre E-Mail-Adresse", { errors: errors.email ?? [] }),
      field("domains", "checks", "Welche Bereiche", { choices: choices(["sleep", "Schlaf"], ["lab", "Labor"]) }),
      field("items", "checks", "Was sie davon sieht", {
        values: ["values"],
        choices: choices(["values", "Werte"], ["export", "Herunterladen"]),
      }),
      field("document_categories", "checks", "Dokumente dieser Arten", { choices: choices(["report", "Befund"]) }),
      field("documents", "checks", "Einzelne Dokumente"),
      field("suggest_plan", "checkbox", "Termine vorschlagen", { help: "Ein Vorschlag wartet im Kalender." }),
      field("duration", "radio", "Wie lange (Einladung)", {
        value: "0",
        choices: choices(["90", "3 Monate"], ["0", "bis ich sie beende"]),
      }),
      field("link_duration", "radio", "Wie lange (Link)", {
        value: "7",
        choices: choices(["1", "1 Tag"], ["7", "7 Tage"]),
      }),
      field("link_until", "date", "Bis"),
      field("consent", "checkbox", "Ich willige ein.", { required: true }),
    ],
  },
  scope: [{ key: "sleep", label: "Schlaf", limited: false, values: [{ code: "ahi", name: "AHI", checked: false }] }],
  usual: ["Schlaf", "Labor"],
  usual_on: false,
  linked: "",
});
const edit: EditShare = {
  id: 4,
  label: "Dr. Synthetic",
  account: true,
  form: {
    errors: [],
    fields: [
      field("label", "text", "Für wen", { value: "Dr. Synthetic" }),
      field("role", "select", "Beziehung", {
        value: "doctor",
        choices: choices(["doctor", "Ärztin oder Arzt"], ["therapist", "Therapeutin"]),
      }),
      field("domains", "checks", "Welche Bereiche", {
        values: ["sleep"],
        choices: choices(["sleep", "Schlaf"], ["lab", "Labor"]),
      }),
      field("items", "checks", "Was sie davon sieht", { values: ["values"], choices: choices(["values", "Werte"]) }),
      field("document_categories", "checks", "Dokumente dieser Arten"),
      field("documents", "checks", "Einzelne Dokumente"),
      field("suggest_plan", "checkbox", "Termine vorschlagen", { value: "on" }),
    ],
  },
  scope: [{ key: "sleep", label: "Schlaf", limited: true, values: [{ code: "ahi", name: "AHI", checked: true }] }],
  focus: [{ name: "AHI", reason: "Therapie prüfen" }],
};
const asked: Asked = {
  name: "Dr. Anna Synthetic",
  who_note: "Ärztin",
  opens: ["Labor"],
  rows: [
    { code: "ahi", name: "AHI", reason: "Therapie prüfen", area: "Schlaf", opens: false, adds: true },
    { code: "hba1c", name: "HbA1c", reason: "", area: "Labor", opens: true, adds: false },
  ],
};
const calls: { method: string; url: string; search: string; body: unknown }[] = [];
let made = {
  made: "account",
  page: form(),
  said: [{ level: "success", text: "Die Freigabe wurde angelegt.", html: false }],
};
let links = 0;

function show(path: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren(sharingRoutes(root)),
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
  links = 0;
  made = {
    made: "account",
    page: form(),
    said: [{ level: "success", text: "Die Freigabe wurde angelegt.", html: false }],
  };
  setBoot({ formal: false, brand: "kindly", frame: "sharing" });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      const url = new URL(request.url);
      const path = url.pathname;
      calls.push({ method: request.method, url: path, search: url.search, body: text ? JSON.parse(text) : null });
      const done = { saved: true, said: [{ level: "success", text: "Erledigt.", html: false }] };
      let answer: unknown = shares;
      let status = 200;
      if (path.endsWith("/relations"))
        answer = [
          { key: "doctor", name: "Ärztin oder Arzt", group: "medical" },
          { key: "friend", name: "Freundin oder Freund", group: "private" },
        ];
      else if (path.endsWith("/sharing/new"))
        answer = request.method === "GET" ? { ...form(), usual_on: url.search.includes("usual") } : made;
      else if (path.endsWith("/link")) {
        links += 1;
        if (links > 1) status = 404;
        answer = { url: "https://kindly.example/s/abc/", code: "ABCD-EFGH", until: "19.12.2026 10:00" };
      } else if (path.endsWith("/4/edit")) answer = edit;
      else if (path.endsWith("/sharing/4") && request.method === "PUT")
        answer = { saved: true, page: edit, said: done.said };
      else if (path.endsWith("/4/request")) answer = request.method === "GET" ? asked : done;
      else if (request.method !== "GET") answer = done;
      return new Response(JSON.stringify(answer), { status, headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("my shares", () => {
  it("show each share with what it covers, and say an open request", async () => {
    show("/sharing/");
    const shown = (await screen.findByRole("heading", { name: "Dr. Synthetic" })).closest("article") as HTMLElement;
    expect(within(shown).getByText("Schlaf (ausgewählte Werte)")).toBeTruthy();
    expect(within(shown).getByText(/eigene Angabe, nicht geprüft/)).toBeTruthy();
    expect(within(shown).getByText("Labor ⏸").getAttribute("title")).toBe("ruht: Funktion ausgeschaltet");
    expect(within(shown).getByText("2 vereinbarte Werte")).toBeTruthy();
    expect(screen.getByText(/Dr. Anna Synthetic fragt einen Schwerpunkt an/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "1 Person teilt mit dir →" }).getAttribute("href")).toBe("/care/");
    expect(screen.getByText("1 beendete Freigabe")).toBeTruthy();
    fireEvent.click(within(shown).getByRole("button", { name: "Mit dem Team teilen" }));
    await waitFor(() => expect(sent("/4/team").length).toBe(1));
    expect(await screen.findByText("Erledigt.")).toBeTruthy();
  });

  it("ends a share only after asking once more, in place", async () => {
    show("/sharing/");
    fireEvent.click(await screen.findByRole("button", { name: "Freigabe beenden: Dr. Synthetic" }));
    expect(screen.getByText(/Die Person sieht deine Daten dann nicht mehr/)).toBeTruthy();
    expect(sent("/4/end").length).toBe(0);
    fireEvent.click(screen.getByRole("button", { name: "Abbrechen" }));
    fireEvent.click(screen.getByRole("button", { name: "Freigabe beenden: Dr. Synthetic" }));
    fireEvent.click(screen.getByRole("button", { name: "Ja, beenden" }));
    await waitFor(() => expect(sent("/4/end").length).toBe(1));
  });
});

describe("a new share", () => {
  it("asks first with whom, then shows the server's form with nothing ticked that it did not tick", async () => {
    const router = show("/sharing/new/");
    fireEvent.click(await screen.findByRole("link", { name: "Ärztin oder Arzt" }));
    await waitFor(() => expect(router.state.location.search).toEqual({ role: "doctor" }));
    expect(await screen.findByRole("heading", { name: "Teilen mit: Ärztin oder Arzt" })).toBeTruthy();
    expect((screen.getByLabelText("Schlaf") as HTMLInputElement).checked).toBe(false);
    expect((screen.getByLabelText("Werte") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("Ich willige ein.") as HTMLInputElement).checked).toBe(false);
    expect(screen.getByLabelText("Ihre E-Mail-Adresse")).toBeTruthy(); // an invitation: the address, no link's duration
    expect(screen.queryByText("Wie lange (Link)")).toBeNull();
    expect(screen.getByText("Vor- und Nachname.")).toBeTruthy(); // the server's help
    fireEvent.click(screen.getByRole("link", { name: "Diese anhaken" }));
    await waitFor(() =>
      expect(calls.some((call) => call.method === "GET" && call.search.includes("usual=true"))).toBe(true),
    );
  });

  it("sends what was chosen, shows the server's errors at their fields, and then goes to the shares", async () => {
    const router = show("/sharing/new/?role=doctor");
    fireEvent.change(await screen.findByLabelText("Für wen"), { target: { value: "Dr. Synthetic" } });
    fireEvent.click(screen.getByLabelText("Schlaf"));
    fireEvent.click(screen.getByLabelText("Schlaf: nur die unten angehakten Werte"));
    fireEvent.click(screen.getByLabelText("AHI"));
    fireEvent.click(screen.getByLabelText(/Termine vorschlagen/));
    fireEvent.click(screen.getByLabelText("Ich willige ein."));
    made = {
      made: "",
      page: form({ email: ["Bitte die E-Mail-Adresse eintragen."], "": ["Heute viele Einladungen."] }),
      said: [],
    };
    fireEvent.click(screen.getByRole("button", { name: "Freigeben" }));
    expect(await screen.findByText("Bitte die E-Mail-Adresse eintragen.")).toBeTruthy();
    expect(screen.getByText("Heute viele Einladungen.")).toBeTruthy();
    expect((screen.getByLabelText("Für wen") as HTMLInputElement).value).toBe("Dr. Synthetic"); // what was typed stays
    expect(sent("/sharing/new")[0]?.body).toEqual({
      values: {
        role: "doctor",
        kind: "account",
        label: "Dr. Synthetic",
        official_name: "Pat Synthetic",
        email: "",
        domains: ["sleep"],
        items: ["values"],
        document_categories: [],
        documents: [],
        suggest_plan: true,
        duration: "0",
        link_duration: "7",
        link_until: "",
        consent: true,
        limit_sleep: true,
        value_sleep: ["ahi"],
      },
    });
    made = {
      made: "account",
      page: form(),
      said: [{ level: "success", text: "Die Freigabe wurde angelegt.", html: false }],
    };
    fireEvent.click(screen.getByRole("button", { name: "Freigeben" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/sharing/"));
    expect(await screen.findByText("Die Freigabe wurde angelegt.")).toBeTruthy(); // said once, on the overview
  });

  it("shows a link and its code once and keeps them nowhere", async () => {
    made = { made: "link", page: form(), said: [] };
    const router = show("/sharing/new/?role=doctor");
    fireEvent.click(await screen.findByLabelText(/Link mit Zugangscode/));
    expect(screen.getByText("Wie lange (Link)")).toBeTruthy();
    expect(screen.queryByLabelText("Ihre E-Mail-Adresse")).toBeNull(); // no address, no documents, no permissions by link
    expect(screen.queryByText("Was die Person darf")).toBeNull();
    fireEvent.change(screen.getByLabelText("Für wen"), { target: { value: "Termin am Montag" } });
    fireEvent.click(screen.getByRole("button", { name: "Freigeben" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/sharing/new/link/"));
    expect(await screen.findByText("ABCD-EFGH")).toBeTruthy();
    expect((screen.getByLabelText("Link") as HTMLInputElement).value).toBe("https://kindly.example/s/abc/");
    expect(screen.getByText(/Gilt bis 19.12.2026 10:00/)).toBeTruthy();
    expect(links).toBe(1);
    expect(window.localStorage.length).toBe(0);
  });

  it("reads the address of a new share", () => {
    expect(readNew({ role: "doctor", usual: 1, contact: 7 })).toEqual({ role: "doctor", usual: 1, contact: 7 });
    expect(readNew({ role: "doctor", usual: "1", contact: "7" })).toEqual({ role: "doctor", usual: 1, contact: 7 });
    expect(readNew({ usual: "0", contact: "x", other: "x" })).toEqual({});
  });
});

describe("changing a share and deciding on a request", () => {
  it("changes what a share covers and takes the agreed focus back", async () => {
    const router = show("/sharing/4/edit/");
    expect(await screen.findByRole("heading", { name: "Freigabe für Dr. Synthetic ändern" })).toBeTruthy();
    expect((screen.getByLabelText("AHI") as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Schwerpunkt zurücknehmen" }));
    await waitFor(() => expect(sent("/4/focus").length).toBe(1));
    await waitFor(() => expect(screen.queryByRole("heading", { name: "Vereinbarter Schwerpunkt" })).toBeNull());
    fireEvent.click(screen.getByLabelText("Labor"));
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/sharing/"));
    expect(sent("/sharing/4")[0]?.body).toMatchObject({
      values: {
        label: "Dr. Synthetic",
        domains: ["sleep", "lab"],
        suggest_plan: true,
        limit_sleep: true,
        value_sleep: ["ahi"],
      },
    });
  });

  it("does not tick a value that would open a new area, and shares only that value when it is ticked", async () => {
    const router = show("/sharing/4/request/");
    expect(await screen.findByRole("heading", { name: "Dr. Anna Synthetic fragt einen Schwerpunkt an" })).toBeTruthy();
    expect((screen.getByLabelText("AHI") as HTMLInputElement).checked).toBe(true);
    expect((screen.getByLabelText("HbA1c") as HTMLInputElement).checked).toBe(false);
    expect((screen.getByLabelText("nur diesen Wert") as HTMLInputElement).checked).toBe(true);
    expect(screen.getByText(/Damit gibst du mehr frei als bisher/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Angehakte Werte freigeben" }));
    await waitFor(() => expect(sent("/4/request")[0]?.body).toEqual({ approve: true, keep: ["ahi"], only: [] }));
    await waitFor(() => expect(router.state.location.pathname).toBe("/sharing/"));
  });
});
