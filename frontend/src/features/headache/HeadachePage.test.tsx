import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Diary } from "./api";
import { headacheRoute } from "./route";

// Synthetic: one attack today, two months, a pattern named by the server.
const diary: Diary = {
  day: "2026-12-12",
  today: "2026-12-12",
  day_title: "",
  attacks: ["09:00 · Stärke 7 · 3 h"],
  free: false,
  kinds: [
    { key: "migraine", label: "wie Migräne" },
    { key: "unsure", label: "weiß nicht" },
  ],
  symptoms: [{ key: "nausea", label: "Übelkeit" }],
  effects: [{ key: "2", label: "gut" }],
  meds: [{ key: "00000000-0000-4000-8000-000000000001", label: "Synthetic Triptan" }],
  months: [{ month: "Dezember 2026", attacks: 3, days: 2, acute_days: 1, strength: "6,5" }],
  recent: [{ day: "Sa 12.12.", text: " 09:00: Stärke 7, 3 h, wie Migräne · Übelkeit" }],
  hints: ["In den Nächten vor Attacken hast du weniger geschlafen als in anderen Nächten."],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Diary = diary;

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([headacheRoute(root)]),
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
  shown = diary;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "POST" ? await request.clone().text() : "";
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const answer =
        request.method === "GET"
          ? shown
          : { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the headache diary", () => {
  it("notes a day without headache as an explicit zero, and takes it back", async () => {
    shown = { ...diary, attacks: [] };
    page("/headache/");
    fireEvent.click(await screen.findByRole("button", { name: "Heute keine Kopfschmerzen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/headache/free");
    expect(sent()[0]?.body).toEqual({ day: "2026-12-12", free: true });
  });

  it("shows a day noted as free, with a way back", async () => {
    shown = { ...diary, attacks: [], free: true };
    page("/headache/");
    expect(await screen.findByText(/Für heute notiert: keine Kopfschmerzen/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Zurücknehmen" }));
    await waitFor(() => expect(sent()[0]?.body).toEqual({ day: "2026-12-12", free: false }));
  });

  it("notes an attack and goes to its day", async () => {
    const router = page("/headache/");
    fireEvent.change(await screen.findByLabelText("Stärke von 0 bis 10"), { target: { value: "6" } });
    fireEvent.change(screen.getByLabelText("Tag"), { target: { value: "2026-12-10" } });
    fireEvent.change(screen.getByLabelText("Dauer in Stunden"), { target: { value: "2.5" } });
    fireEvent.click(screen.getByLabelText("wie Migräne"));
    fireEvent.click(screen.getByLabelText("Übelkeit"));
    fireEvent.change(screen.getByLabelText("Akutmittel"), { target: { value: diary.meds[0]?.key } });
    fireEvent.change(screen.getByLabelText("Wie hat es gewirkt?"), { target: { value: "2" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({
      day: "2026-12-10",
      start: "",
      hours: "2.5",
      strength: "6",
      kind: "migraine",
      symptoms: ["nausea"],
      med: diary.meds[0]?.key,
      effect: "2",
    });
    await waitFor(() => expect(router.state.location.search).toEqual({ d: "2026-12-10" }));
    expect(new URL(calls.at(-1)?.url ?? "").search).toBe("?d=2026-12-10");
  });

  it("counts the months plainly, and names a pattern only as a pattern", async () => {
    page("/headache/?d=2026-12-12");
    expect(await screen.findByText("09:00 · Stärke 7 · 3 h")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 3, name: "Heute" })).toBeTruthy();
    expect(screen.getByRole("row", { name: "Dezember 2026 3 2 1 6,5" })).toBeTruthy();
    expect(screen.getByText(/schlicht gezählt/)).toBeTruthy();
    expect(screen.getByText(diary.hints[0] ?? "")).toBeTruthy();
    expect(screen.getByText(/keine Ursache und keine Vorhersage/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "entfernen: 09:00 · Stärke 7 · 3 h" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("DELETE");
    expect(sent()[0]?.url).toContain("/api/v1/headache/2026-12-12/0");
  });

  it("points to the analyses when no pattern is named, and to the medication plan without medications", async () => {
    shown = { ...diary, hints: [], meds: [], attacks: [], recent: [], day: "2026-12-10", day_title: "10.12.2026" };
    setBoot({ formal: true });
    page("/headache/?d=2026-12-10");
    expect(await screen.findByRole("link", { name: "Zu den Analysen" })).toBeTruthy();
    expect(screen.queryByText(/keine Ursache und keine Vorhersage/)).toBeNull();
    expect(screen.getByRole("link", { name: "Medikationsplan" }).getAttribute("href")).toBe("/medications/");
    expect(screen.getByText(/Notieren Sie jede Attacke/)).toBeTruthy();
    expect((screen.getByLabelText("Tag") as HTMLInputElement).value).toBe("2026-12-10");
  });
});
