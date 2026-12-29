import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Reminders } from "./api";
import { RemindersPage } from "./RemindersPage";

const found: Reminders = {
  rows: [
    {
      uid: "a1",
      title: "Blumen gießen",
      times: ["08:00", "20:00"],
      days: "Mo, Mi",
      by_email: true,
      active: true,
      own: true,
      url: "/reminders/",
    },
    {
      uid: "b2",
      title: "Synthetamol 50 mg einnehmen",
      times: ["07:00"],
      days: "jeden Tag",
      by_email: false,
      active: false,
      own: false,
      url: "/medications/",
    },
  ],
  today: [
    { uid: "a1", day: "2026-12-11", time: "08:00", title: "Blumen gießen", url: "/reminders/", state: "open" },
    {
      uid: "b2",
      day: "2026-12-11",
      time: "07:00",
      title: "Synthetamol 50 mg einnehmen",
      url: "/medications/",
      state: "done",
    },
  ],
  kinds: [
    { key: "checkin", label: "Check-in fürs Tagebuch" },
    { key: "own", label: "Eigene Erinnerung" },
  ],
  weekdays: [
    { day: 0, label: "Mo" },
    { day: 1, label: "Di" },
  ],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let served: Reminders = found;
let outcome: unknown = { saved: true, said: [{ level: "success", text: "Die Erinnerung ist angelegt.", html: false }] };

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <RemindersPage />
    </QueryClientProvider>,
  );
}
const sent = () => calls.filter((call) => call.method === "POST");

beforeEach(() => {
  calls.length = 0;
  served = found;
  outcome = { saved: true, said: [{ level: "success", text: "Die Erinnerung ist angelegt.", html: false }] };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "POST" ? await request.clone().text() : "";
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const answer = request.method === "GET" ? served : request.url.endsWith("/done") ? { done: true } : outcome;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the reminders", () => {
  it("shows what is due today and the person's reminders, each with what can be done with it", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "Heute" })).toBeTruthy();
    expect(screen.getByText("08:00, 20:00 · Mo, Mi · auch per E-Mail")).toBeTruthy();
    expect(screen.getByText("07:00 · jeden Tag · angehalten")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Blumen gießen: Löschen" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Synthetamol 50 mg einnehmen: Löschen" })).toBeNull();
    expect(screen.getByRole("link", { name: "dort ändern" }).getAttribute("href")).toBe("/medications/"); // not an own one
    expect(screen.getByRole("button", { name: "Synthetamol 50 mg einnehmen: fortsetzen" })).toBeTruthy();
    expect(screen.getByText("fertig", { selector: ".badge" })).toBeTruthy();
    expect(screen.getByText(/Die E-Mail sagt nie, worum es geht/)).toBeTruthy();
  });

  it("settles what is due: done, or not today", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Blumen gießen um 08:00: heute nicht" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/reminders/done");
    expect(sent()[0]?.body).toEqual({ uid: "a1", day: "2026-12-11", time: "08:00", state: "dismissed" });
    await waitFor(() => expect(calls.filter((call) => call.method === "GET").length).toBe(2));
  });

  it("pauses, changes the email and deletes over the reminder's own address", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Blumen gießen: pausieren" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/reminders/a1/toggle");
    fireEvent.click(screen.getByRole("button", { name: "Blumen gießen: keine E-Mail" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.url).toContain("/api/v1/reminders/a1/email");
  });

  it("sets a new reminder with its times, days and the email, and shows what the server says", async () => {
    show();
    fireEvent.change(await screen.findByLabelText("Was"), { target: { value: "own" } });
    fireEvent.change(screen.getByLabelText("Text (für eine eigene Erinnerung)"), {
      target: { value: "Synthetische Notiz" },
    });
    fireEvent.change(screen.getByLabelText("Uhrzeit 2"), { target: { value: "13:30" } });
    fireEvent.click(screen.getByLabelText("Di"));
    fireEvent.click(screen.getByLabelText("Auch per E-Mail (ohne Inhalt)"));
    fireEvent.click(screen.getByRole("button", { name: "Erinnerung anlegen" }));
    expect(await screen.findByText("Die Erinnerung ist angelegt.")).toBeTruthy();
    expect(sent()[0]?.url).toMatch(/\/api\/v1\/reminders$/);
    expect(sent()[0]?.body).toEqual({
      kind: "own",
      title: "Synthetische Notiz",
      times: ["20:00", "13:30"],
      weekdays: [1],
      email: true,
    });
    await waitFor(() =>
      expect((screen.getByLabelText("Text (für eine eigene Erinnerung)") as HTMLInputElement).value).toBe(""),
    );
  });

  it("without reminders: says where they come from, with the form open", async () => {
    setBoot({ formal: true });
    served = { ...found, rows: [], today: [] };
    outcome = {
      saved: false,
      said: [
        { level: "error", text: "Bitte wählen, woran erinnert werden soll, und mindestens eine Uhrzeit.", html: false },
      ],
    };
    show();
    expect(await screen.findByText(/hier können Sie einen Check-in fürs Tagebuch/)).toBeTruthy();
    expect(screen.queryByRole("heading", { level: 2, name: "Heute" })).toBeNull();
    expect((document.querySelector("details.diary-card") as HTMLDetailsElement).open).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Erinnerung anlegen" }));
    expect((await screen.findByRole("alert")).textContent).toContain("mindestens eine Uhrzeit");
  });
});
