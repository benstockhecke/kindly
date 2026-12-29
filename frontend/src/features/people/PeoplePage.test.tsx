import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { People } from "./api";
import { PeoplePage } from "./PeoplePage";

const people: People = {
  accesses: [{ who: "Dr. Synthetic", ago: "3 Tage" }],
  shares: [{ who: "Dr. Synthetic", role: "Psychotherapie", until: "2027-01-31", areas: ["Schlaf", "Stimmung"] }],
  shares_more: 2,
  contacts: [{ name: "Praxis Beispiel", organisation: "MVZ Nord", role: "Hausarzt", in_crisis_plan: true }],
  contacts_total: 4,
  received: 1,
  proxy: true,
  note_targets: [
    { share: 7, name: "Dr. Synthetic" },
    { share: 9, name: "Pflege Beispiel" },
  ],
  notes: [{ id: 3, at: "2026-12-10T09:00:00Z", text: "Synthetisches Thema" }],
  sharing: "/sharing/",
  address_book: "/contacts/",
  shared_with_me: "/care/",
};

interface Call {
  method: string;
  url: string;
  body: unknown;
}
const calls: Call[] = [];
let served: People = people;
let outcome = { saved: true, said: [{ level: "success", text: "Die Notiz liegt für sie bereit.", html: false }] };

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <PeoplePage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  calls.length = 0;
  served = people;
  outcome = { saved: true, said: [{ level: "success", text: "Die Notiz liegt für sie bereit.", html: false }] };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const body = request.method === "POST" ? await request.clone().json() : null;
      calls.push({ method: request.method, url: request.url, body });
      const answer = request.method === "GET" ? served : outcome;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("People", () => {
  it("shows who looked, the shares, the contacts and who shares with the person", async () => {
    show();
    expect(await screen.findByText("· 3 Tage")).toBeTruthy();
    expect(screen.getByText("· Psychotherapie · bis 31.01.2027")).toBeTruthy();
    expect(screen.getByText("Schlaf, Stimmung")).toBeTruthy();
    expect(screen.getByRole("link", { name: "2 weitere · Freigaben verwalten" }).getAttribute("href")).toBe(
      "/sharing/",
    );
    expect(screen.getByText("Hausarzt · im Krisenplan")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Alle 4 Kontakte" }).getAttribute("href")).toBe("/contacts/");
    expect(screen.getByText("1 Person teilt mit dir. Du darfst für jemanden handeln.")).toBeTruthy();
    expect(document.title).toBe("Personen · kindly");
  });

  it("says so when there is nothing yet, and leaves the notes out without someone to write to", async () => {
    setBoot({ formal: true });
    served = {
      ...people,
      accesses: [],
      shares: [],
      shares_more: 0,
      contacts: [],
      contacts_total: 0,
      received: 0,
      note_targets: [],
      notes: [],
    };
    show();
    expect(await screen.findByText("Noch niemand hat Ihre geteilten Daten angesehen.")).toBeTruthy();
    expect(screen.getByText("Sie teilen gerade nichts.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Kontakt hinzufügen" })).toBeTruthy();
    expect(screen.queryByText("Mit mir geteilt")).toBeNull();
    expect(screen.queryByText("Für die nächste Stunde")).toBeNull();
  });

  it("leaves a note for the chosen person and shows what the server says", async () => {
    show();
    fireEvent.change(await screen.findByLabelText("Für"), { target: { value: "9" } });
    fireEvent.change(screen.getByLabelText("Notiz"), { target: { value: "Über den Schlaf sprechen" } });
    fireEvent.click(screen.getByRole("button", { name: "Notiz hinterlassen" }));
    expect(await screen.findByText("Die Notiz liegt für sie bereit.")).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.url).toContain("/api/v1/sharing/notes");
    expect(post?.body).toEqual({ share: 9, text: "Über den Schlaf sprechen" });
    await waitFor(() => expect((screen.getByLabelText("Notiz") as HTMLTextAreaElement).value).toBe(""));
    expect(calls.filter((call) => call.method === "GET").length).toBe(2); // the list of notes is asked again
  });

  it("keeps the text when the server refuses it, and deletes a note", async () => {
    outcome = {
      saved: false,
      said: [{ level: "error", text: "Bitte wähle, für wen, und schreib etwas.", html: false }],
    };
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Notiz hinterlassen" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Bitte wähle");
    expect(screen.getByText(/10\.12\.2026: Synthetisches Thema/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Löschen" }));
    await waitFor(() => expect(calls.some((call) => call.method === "DELETE")).toBe(true));
    expect(calls.find((call) => call.method === "DELETE")?.url).toContain("/api/v1/sharing/notes/3");
  });
});
