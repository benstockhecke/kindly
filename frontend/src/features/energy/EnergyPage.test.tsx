import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Pacing } from "./api";
import { EnergyPage } from "./EnergyPage";

// Synthetic: two days, a limit of 110, one day after big strain.
const pacing: Pacing = {
  levels: [
    { value: 0, label: "sehr wenig" },
    { value: 50, label: "etwas" },
    { value: 100, label: "reichlich" },
  ],
  hint: true,
  limit: 110,
  rows: [{ day: "Sa 12.12.", steps: "4.200", above: "12", energy: "50", mood: "–" }],
  after: ["Nach Do 10.12. (11.800 Schritte): Energie am Tag danach 25, zwei Tage danach 50 (sonst 60)"],
};
const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Pacing = pacing;

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <EnergyPage />
    </QueryClientProvider>,
  );
}
const sent = () => calls.filter((call) => call.method !== "GET");

beforeEach(() => {
  calls.length = 0;
  shown = pacing;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const answer =
        request.method === "GET" ? shown : { saved: true, said: [{ level: "success", text: "Notiert.", html: false }] };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("energy and strain", () => {
  it("takes one tap, and describes the days as they were", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "etwas" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ energy: 50 });
    expect(await screen.findByText("Notiert.")).toBeTruthy();
    expect(screen.getByText(/Vielleicht tut dir heute weniger gut/)).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "Minuten über 110/min" })).toBeTruthy();
    expect(screen.getByText(pacing.after[0] ?? "")).toBeTruthy();
    expect(screen.getByText("Beschrieben, wie es war, keine Vorhersage.")).toBeTruthy();
    expect(screen.getByText(/kindly schlägt keine Grenze vor/)).toBeTruthy();
  });

  it("has no column for the limit while none is set, and saves the person's own", async () => {
    shown = { ...pacing, limit: null, hint: false, after: [] };
    setBoot({ formal: true });
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "Wie viel Energie haben Sie gerade?" })).toBeTruthy();
    expect(screen.queryByRole("columnheader", { name: /Minuten über/ })).toBeNull();
    expect(screen.queryByRole("note")).toBeNull();
    fireEvent.change(screen.getByLabelText("Grenze (Schläge pro Minute)"), { target: { value: "105" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/energy/limit");
    expect(sent()[0]?.body).toEqual({ limit: 105 });
  });
});
