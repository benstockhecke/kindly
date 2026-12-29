import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { AddressBook, Contact } from "./api";
import { ContactsPage } from "./ContactsPage";

const doc: Contact = {
  id: 3,
  name: "Dr. Anna Weber",
  organisation: "Praxis am Markt",
  phone: "0999 111",
  email: "praxis@example.com",
  address: "Markt 1, Beispielstadt",
  profession: "Psychotherapie",
  role: "psychotherapy",
  role_name: "Psychotherapie",
  note: "",
  in_crisis_plan: true,
  linked: true,
  gone: false,
  changes: [{ field: "phone", before: "0123 456", after: "0999 111" }],
};
const friend: Contact = {
  id: 5,
  name: "Synthetic Friend",
  organisation: "",
  phone: "0170 1",
  email: "",
  address: "",
  profession: "",
  role: "private",
  role_name: "Privat",
  note: "seit der Schule",
  in_crisis_plan: false,
  linked: false,
  gone: false,
  changes: [],
};
const book: AddressBook = {
  professional: [doc],
  private: [friend],
  roles: [
    { key: "psychotherapy", label: "Psychotherapie" },
    { key: "private", label: "Privat" },
    { key: "other", label: "Andere" },
  ],
  min_query: 3,
};

const calls: { method: string; url: string; body: unknown }[] = [];
let served: AddressBook = book;
let directory: unknown = { results: [], limited: false };
let outcome: unknown = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <ContactsPage />
    </QueryClientProvider>,
  );
}
const sent = () => calls.filter((call) => call.method !== "GET");
const card = (name: string) => within(screen.getByRole("heading", { level: 3, name }).closest("li") as HTMLElement);

beforeEach(() => {
  calls.length = 0;
  served = book;
  directory = { results: [], limited: false };
  outcome = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const answer = request.method !== "GET" ? outcome : request.url.includes("/directory") ? directory : served;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the address book", () => {
  it("shows the contacts in their two groups, and what a linked professional changed", async () => {
    show();
    expect(await screen.findByText("Dr. Anna Weber hat die Kontaktdaten geändert.")).toBeTruthy();
    expect(screen.getByText("0123 456").tagName).toBe("S"); // the old number, struck through
    expect(card("Dr. Anna Weber").getByText("kindly-Konto")).toBeTruthy();
    expect(card("Dr. Anna Weber").getByText("Psychotherapie · Praxis am Markt")).toBeTruthy();
    expect(card("Dr. Anna Weber").getByRole("link", { name: "0999 111" }).getAttribute("href")).toBe("tel:0999111");
    expect(card("Dr. Anna Weber").getByText("✓ in meinem Krisenplan")).toBeTruthy();
    expect(card("Dr. Anna Weber").queryByLabelText("Name")).toBeNull(); // details come from the account
    expect(card("Synthetic Friend").getByLabelText("Name")).toBeTruthy();
    expect(card("Synthetic Friend").queryByRole("link", { name: "Daten mit diesem Kontakt teilen" })).toBeNull(); // no email
    fireEvent.click(screen.getByRole("button", { name: "Verstanden" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/contacts/3/seen");
  });

  it("changes an own contact, unlinks a linked one and deletes", async () => {
    show();
    await screen.findByRole("heading", { level: 3, name: "Synthetic Friend" });
    const own = card("Synthetic Friend");
    fireEvent.change(own.getByLabelText("Telefon"), { target: { value: "0170 2" } });
    fireEvent.click(own.getByLabelText("In meinem Krisenplan zeigen"));
    fireEvent.click(own.getByRole("button", { name: "Speichern", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.url).toContain("/api/v1/contacts/5");
    expect(sent()[0]?.body).toMatchObject({
      name: "Synthetic Friend",
      phone: "0170 2",
      role: "private",
      in_crisis_plan: true,
    });
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
    fireEvent.click(card("Dr. Anna Weber").getByRole("button", { name: "Verknüpfung lösen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.url).toContain("/api/v1/contacts/3/unlink");
    fireEvent.click(card("Synthetic Friend").getByRole("button", { name: "Löschen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(sent()[2]?.url).toContain("/api/v1/contacts/5/delete");
  });

  it("looks for professionals while the person types, announces them and links the chosen one by its token", async () => {
    directory = {
      results: [
        {
          token: "tok-1",
          name: "Dr. Anna Weber",
          profession: "Psychotherapie",
          organisation: "Praxis am Markt",
          address: "Beispielstadt",
        },
      ],
      limited: false,
    };
    show();
    const name = await screen.findByPlaceholderText("z. B. Dr. Anna Weber oder Praxis am Markt");
    fireEvent.change(name, { target: { value: "We" } });
    await new Promise((resolve) => setTimeout(resolve, 320));
    expect(calls.some((call) => call.url.includes("/directory"))).toBe(false); // three letters at least
    fireEvent.change(name, { target: { value: "Weber" } });
    fireEvent.click(
      await screen.findByRole("button", {
        name: /Dr\. Anna Weber.*Psychotherapie · Praxis am Markt · Beispielstadt/,
        hidden: true,
      }),
    );
    expect(calls.find((call) => call.url.includes("/directory"))?.url).toContain("q=Weber");
    expect(screen.getByText("✓ Dr. Anna Weber")).toBeTruthy();
    const adding = within(document.querySelector("details.diary-card") as HTMLElement);
    expect(adding.queryByLabelText("Praxis oder Einrichtung")).toBeNull(); // the details come from the account
    fireEvent.click(screen.getByRole("button", { name: "Hinzufügen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toMatch(/\/api\/v1\/contacts$/);
    expect(sent()[0]?.body).toEqual({ professional: "tok-1", role: "other", note: "" });
  });

  it("adds an own contact when nobody is chosen, and says so when the directory is limited", async () => {
    setBoot({ formal: true });
    served = { ...book, professional: [], private: [] };
    directory = { results: [], limited: true };
    show();
    expect((await screen.findAllByText("Noch keine Kontakte.")).length).toBe(2);
    expect((document.querySelector("details.diary-card") as HTMLDetailsElement).open).toBe(true);
    fireEvent.change(screen.getByLabelText("Name"), { target: { value: "Synthetic Partner" } });
    expect(await screen.findByText(/Sie haben sehr oft gesucht/)).toBeTruthy();
    expect(screen.getByText("Keine Fachleute gefunden.")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Telefon"), { target: { value: "0170 1" } });
    fireEvent.change(screen.getByLabelText("Rolle"), { target: { value: "private" } });
    fireEvent.click(screen.getByRole("button", { name: "Hinzufügen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({
      name: "Synthetic Partner",
      organisation: "",
      phone: "0170 1",
      email: "",
      address: "",
      role: "private",
      note: "",
    });
  });
});
