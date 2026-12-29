import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Card, Editing, MedsData } from "./api";
import { medsRoute, readSearch, supplementsRoute } from "./route";

// Synthetic: a tablet twice a day with a photo, one taken when needed, an earlier one.
const UID = "00000000-0000-4000-8000-000000000001";
const NEEDED = "00000000-0000-4000-8000-000000000002";
const OLD = "00000000-0000-4000-8000-000000000003";
const tablet: Card = {
  uid: UID,
  label: "Synthetol 50 mg",
  form: "Tablette oder Kapsel",
  active: "Synthetamolum",
  line: "1 Tablette · 08:00, 20:00 · für Blutdruck",
  note: "zum Essen",
  as_needed: false,
  unreminded: true,
  assume_taken: false,
  photo: `/medications/photo/${UID}/`,
  intake: "Letzte 14 Tage: 20 von 28 Einnahmen als genommen markiert (71 %).",
  needed: "",
  effects: ["03.12.2026: Schwindel (leicht)"],
};
const asNeeded: Card = {
  ...tablet,
  uid: NEEDED,
  label: "Synthetic Schmerzmittel",
  active: "",
  line: "bei Bedarf",
  note: "",
  as_needed: true,
  unreminded: false,
  photo: "",
  intake: "",
  needed: "In den letzten 30 Tagen 2-mal genommen.",
  effects: [],
};
const page: MedsData = {
  supplement_page: false,
  today: "2026-12-11",
  day: "2026-12-11",
  first_day: "2026-11-11",
  as_needed: [{ uid: OLD, label: "Synthetic Schmerzmittel" }],
  taken_as_needed: [],
  plan: [
    {
      uid: UID,
      slot: "08:00",
      label: "Synthetol 50 mg",
      dose: "1 Tablette",
      state: "taken",
      assumed: false,
      assume_taken: false,
    },
    {
      uid: UID,
      slot: "20:00",
      label: "Synthetol 50 mg",
      dose: "1 Tablette",
      state: "open",
      assumed: false,
      assume_taken: false,
    },
  ],
  ahead: [],
  current: [tablet, asNeeded],
  ended: [{ uid: OLD, label: "Synthetic alt", until: "01.11.2026" }],
  kinds: [
    { key: "medication", label: "Medikament" },
    { key: "supplement", label: "Nahrungsergänzung" },
  ],
  forms: [
    { key: "tablet", label: "Tablette oder Kapsel" },
    { key: "drops", label: "Tropfen oder Saft" },
  ],
  strengths: ["kaum", "leicht", "spürbar", "stark"],
  lookup_offered: true,
};
const stored: Editing = {
  uid: UID,
  name: "Synthetol",
  active: "",
  strength: "50 mg",
  dose: "1 Tablette",
  reason: "Blutdruck",
  note: "",
  form: "tablet",
  times: ["08:00", "20:00"],
  as_needed: false,
  kind: "medication",
  remind: false,
  assume_taken: false,
  photo: `/medications/photo/${UID}/`,
  start: "2026-11-01",
  end: null,
  by_email: false,
  reading: "done",
  lines: ["SYNTHETOL 50", "Filmtabletten"],
  lookup: {
    status: "found",
    active: "Synthetamolum",
    strength: "50 mg",
    sources: [{ url: "https://example.com/synthetol", title: "Synthetol: Beispiel" }],
  },
  lookup_offered: true,
  lookup_query: "Synthetol 50 mg",
};

const calls: { method: string; url: string; body: unknown }[] = [];
let listed: MedsData = page;
let one: Editing = stored;
let saved: unknown = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }], uid: UID };

function show(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([medsRoute(root), supplementsRoute(root)]),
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
  within(screen.getByRole("heading", { level: 3, name: new RegExp(name) }).closest("article") as HTMLElement);

beforeEach(() => {
  calls.length = 0;
  listed = page;
  one = stored;
  saved = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }], uid: UID };
  setBoot({ formal: false });
  Element.prototype.scrollIntoView = () => {}; // the test environment has none
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const kind = request.headers.get("Content-Type") ?? "";
      let body: unknown = null;
      if (request.method !== "GET" && kind.includes("multipart")) {
        const file = (await request.clone().formData()).get("photo") as File;
        body = { photo: file.size }; // the test environment forgets the name of a copied file
      } else if (request.method !== "GET") {
        const text = await request.clone().text();
        body = text ? JSON.parse(text) : null;
      }
      calls.push({ method: request.method, url: request.url, body });
      const path = new URL(request.url).pathname;
      const answer = request.method !== "GET" ? saved : path.endsWith("/meds") ? listed : one;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("medications", () => {
  it("reads the address strictly", () => {
    expect(readSearch({ edit: UID, add: "supplement" })).toEqual({ edit: UID });
    expect(readSearch({ edit: "x", add: "tea" })).toEqual({});
    expect(readSearch({ add: "supplement" })).toEqual({ add: "supplement" });
  });

  it("takes an answer back, shows a past day and removes an intake when needed (request, 2026-12-14", async () => {
    listed = {
      ...page,
      plan: [
        page.plan[0] as MedsData["plan"][number],
        { ...(page.plan[1] as MedsData["plan"][number]), state: "taken", assumed: true, assume_taken: true },
      ],
      day: "2026-12-09",
      taken_as_needed: [{ id: "17", uid: OLD, label: "Synthetic Schmerzmittel", time: "" }],
    };
    show("/medications/?day=2026-12-09");
    await screen.findByRole("heading", { level: 2, name: /9\. Dezember/ });
    expect(new URL(calls[0]?.url ?? "").search).toBe("?only=medication&day=2026-12-09");
    fireEvent.click(screen.getByRole("button", { name: "Rückgängig: 08:00 Synthetol 50 mg" }));
    fireEvent.click(screen.getByRole("button", { name: "Entfernen: Synthetic Schmerzmittel" }));
    fireEvent.click(screen.getByRole("button", { name: "Synthetic Schmerzmittel: an diesem Tag genommen" }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(sent()[0]?.url).toContain(`/api/v1/meds/${UID}/open`);
    expect(sent()[0]?.body).toMatchObject({ slot: "08:00", day: "2026-12-09" });
    expect(sent()[1]?.url).toContain(`/api/v1/meds/${OLD}/remove_needed`);
    expect(sent()[1]?.body).toMatchObject({ entry: "17", day: "2026-12-09" });
    expect(sent()[2]?.url).toContain(`/api/v1/meds/${OLD}/needed`);
    // taken unless I say otherwise (request, 2026-12-15: only "forgotten" is offered
    expect(screen.getByText("gilt als genommen")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Rückgängig: 20:00 Synthetol 50 mg" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Vergessen: 20:00 Synthetol 50 mg" }));
    await waitFor(() => expect(sent().length).toBe(4));
    expect(sent()[3]?.url).toContain(`/api/v1/meds/${UID}/skipped`);
    expect(sent()[3]?.body).toMatchObject({ slot: "20:00", day: "2026-12-09" });
    expect(screen.getByRole("button", { name: "Zurück zu heute" })).toBeTruthy();
    expect(readSearch({ day: "2026-12-09" })).toEqual({ day: "2026-12-09" });
    expect(readSearch({ day: "gestern" })).toEqual({});
  });

  it("shows today's plan, the cards in the server's words, and that kindly gives no medical advice", async () => {
    show("/medications/");
    await screen.findByRole("heading", { level: 3, name: /Synthetol 50 mg/ });
    expect(screen.getByText(/kindly gibt keinen medizinischen Rat/)).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?only=medication");
    expect(screen.queryByRole("button", { name: "Genommen: 08:00 Synthetol 50 mg" })).toBeNull(); // already taken
    const pill = card("Synthetol 50 mg");
    expect(pill.getByText("Wirkstoff: Synthetamolum")).toBeTruthy();
    expect(pill.getByText("1 Tablette · 08:00, 20:00 · für Blutdruck")).toBeTruthy();
    expect(pill.getByText(/20 von 28 Einnahmen/)).toBeTruthy();
    expect(pill.getByText("03.12.2026: Schwindel (leicht)")).toBeTruthy();
    expect(pill.getByRole("img", { name: "Verpackung von Synthetol 50 mg" }).getAttribute("src")).toBe(tablet.photo);
    expect(pill.getByRole("link", { name: "Ändern" }).getAttribute("href")).toBe(`/medications/?edit=${UID}#med-form`);
    expect(card("Synthetic Schmerzmittel").getByRole("link", { name: "Wirkstoff ermitteln" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "+ Medikament" }).getAttribute("href")).toBe(
      "/medications/?add=medication#med-form",
    );
    expect(document.getElementById("med-form")).toBeNull(); // there are medications: the form waits
    fireEvent.click(screen.getByRole("button", { name: "Nicht genommen: 20:00 Synthetol 50 mg" }));
    fireEvent.click(card("Synthetic Schmerzmittel").getByRole("button", { name: "Jetzt genommen" }));
    fireEvent.change(pill.getByLabelText(/Nebenwirkung notieren/), { target: { value: "Übelkeit" } });
    fireEvent.change(pill.getByLabelText("Wie stark?"), { target: { value: "2" } });
    fireEvent.click(pill.getByRole("button", { name: "Notiz", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(sent()[0]?.url).toContain(`/api/v1/meds/${UID}/skipped`);
    expect(sent()[0]?.body).toMatchObject({ slot: "20:00", day: "2026-12-11" });
    expect(sent()[1]?.url).toContain(`/api/v1/meds/${NEEDED}/needed`);
    expect(sent()[2]?.body).toMatchObject({ text: "Übelkeit", strength: "2" });
  });

  it("adds a supplement on its own page, without a reminder unless asked", async () => {
    listed = { ...page, supplement_page: true, plan: [], current: [], ended: [] };
    setBoot({ formal: true });
    const router = show("/medications/supplements/");
    expect(await screen.findByText("Noch keine Nahrungsergänzung eingetragen.")).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?only=supplement");
    expect(screen.getByText(/Erzählen Sie auch Ihrer Ärztin/)).toBeTruthy();
    expect((screen.getByLabelText("An die Einnahme erinnern") as HTMLInputElement).checked).toBe(false);
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Synthetic D3" } });
    fireEvent.change(screen.getAllByLabelText("Zeitpunkt")[0] as HTMLElement, { target: { value: "09:00" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toMatch(/\/api\/v1\/meds$/);
    expect(sent()[0]?.body).toMatchObject({
      name: "Synthetic D3",
      kind: "supplement",
      times: ["09:00"],
      remind: false,
      form: "tablet",
    });
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
    expect(router.state.location.pathname).toBe("/medications/supplements/");
  });

  it("changes one: what kindly read and found is offered, the photo goes as a file", async () => {
    const router = show(`/medications/?edit=${UID}`);
    const name = (await screen.findByLabelText("Name")) as HTMLInputElement;
    expect(name.value).toBe("Synthetol");
    expect((screen.getAllByLabelText("Zeitpunkt") as HTMLInputElement[]).map((field) => field.value)).toEqual([
      "08:00",
      "20:00",
      "",
    ]);
    expect((document.querySelector("details.more-fields") as HTMLDetailsElement).open).toBe(true); // a reason is stored
    expect(screen.getByText("An die Suchmaschine Kagi geht nur „Synthetol 50 mg“, nichts über dich.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Synthetol: Beispiel" }).getAttribute("rel")).toBe("noopener noreferrer");
    fireEvent.click(screen.getByRole("button", { name: "SYNTHETOL 50" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain(`/api/v1/meds/${UID}/take_line`);
    expect(sent()[0]?.body).toMatchObject({ line: "SYNTHETOL 50" });
    fireEvent.click(screen.getByRole("button", { name: "Übernehmen" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.url).toContain(`/api/v1/meds/${UID}/take_lookup`);
    const file = new File(["synthetic"], "package.jpg", { type: "image/jpeg" });
    fireEvent.change(screen.getByLabelText("Foto der Verpackung ersetzen"), { target: { files: [file] } });
    fireEvent.change(screen.getByLabelText("Dosis"), { target: { value: "2 Tabletten" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(4));
    expect(sent()[2]?.method).toBe("PUT");
    expect(sent()[2]?.body).toMatchObject({
      name: "Synthetol",
      dose: "2 Tabletten",
      times: ["08:00", "20:00"],
      start: "2026-11-01",
      end: "",
    });
    expect(sent()[3]?.url).toContain(`/api/v1/meds/${UID}/photo`);
    expect(sent()[3]?.body).toEqual({ photo: 9 }); // the file itself, as a form
    await waitFor(() => expect(router.state.location.hash).toBe("from-photo")); // the form stays: kindly reads
    expect(router.state.location.search).toEqual({ edit: UID });
  });

  it("says that kindly is reading, and deletes with all entries", async () => {
    one = { ...stored, reading: "pending", lines: [], lookup: null };
    const router = show(`/medications/?edit=${UID}`);
    expect(await screen.findByText("kindly liest die Packung …")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Foto entfernen"));
    fireEvent.click(screen.getByRole("button", { name: "Mit allen Einträgen löschen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain(`/api/v1/meds/${UID}/delete`);
    await waitFor(() => expect(router.state.location.search).toEqual({}));
  });

  it("moves a medication into the archive from its form, keeping its entries (request, 2026-12-17", async () => {
    one = { ...stored, reading: "pending", lines: [], lookup: null };
    const router = show(`/medications/?edit=${UID}`);
    fireEvent.click(await screen.findByRole("button", { name: "Ins Archiv (nehme ich nicht mehr)" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain(`/api/v1/meds/${UID}/stop`);
    await waitFor(() => expect(router.state.location.search).toEqual({}));
  });

  it("offers taking an archived one again in its form", async () => {
    one = { ...stored, end: "2026-12-01", reading: "pending", lines: [], lookup: null };
    show(`/medications/?edit=${UID}`);
    const form = await screen.findByRole("button", { name: "Speichern" });
    const again = within(form.closest("form") as HTMLElement).getByRole("button", { name: "Nehme ich wieder" });
    fireEvent.click(again);
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain(`/api/v1/meds/${UID}/resume`);
  });

  it("keeps the form and what was typed when the server refuses", async () => {
    saved = {
      saved: false,
      said: [{ level: "error", text: "Bitte die Einnahmezeiten angeben.", html: false, field: "times" }],
      uid: null,
    };
    const router = show("/medications/?add=medication");
    fireEvent.change(await screen.findByLabelText("Name"), { target: { value: "Synthetic" } });
    fireEvent.change(screen.getByLabelText("Stärke"), { target: { value: "50 mg" } });
    expect((screen.getByLabelText("An die Einnahme erinnern") as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect((await screen.findAllByText("Bitte die Einnahmezeiten angeben.")).length).toBeGreaterThan(0);
    expect(router.state.location.search).toEqual({ add: "medication" });
    // request, 2026-12-13: nothing typed is lost, and the field that is wrong is marked
    await waitFor(() => expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe("Synthetic"));
    expect((screen.getByLabelText("Stärke") as HTMLInputElement).value).toBe("50 mg");
    const time = screen.getAllByLabelText("Zeitpunkt")[0] as HTMLInputElement;
    expect(time.getAttribute("aria-invalid")).toBe("true");
    expect(document.getElementById(time.getAttribute("aria-describedby") ?? "")?.textContent).toContain(
      "Einnahmezeiten",
    );
  });
});
