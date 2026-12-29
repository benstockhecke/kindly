import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Glance } from "./api";
import { FocusPage } from "./FocusPage";

// Synthetic: one appointment, a medication taken once, one day of the course.
const glance: Glance = {
  day: "Samstag, 12. Dezember",
  items: [{ time: "09:00–09:30", title: "Synthetic call", source: "Synthetic Kalender" }],
  tasks: "3 offen · 1 überfällig",
  meds: [{ label: "Synthetol 10 mg", text: "08:00 ✓ (08:12) · 14:00 –" }],
  course: [{ day: "Sa 12.12.", intakes: "08:12", sleep: "7 h 10 min", resting: "58 /min", mood: "60" }],
  compare: [],
};
let shown: Glance = glance;

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <FocusPage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  shown = glance;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify(shown), { headers: { "Content-Type": "application/json" } })),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("today at a glance", () => {
  it("shows the day, the medications and the course side by side, without rating a medication", async () => {
    show();
    expect(await screen.findByText("Synthetic call")).toBeTruthy();
    expect(screen.getByText("Aufgaben: 3 offen · 1 überfällig")).toBeTruthy();
    expect(screen.getByText(/08:00 ✓ \(08:12\) · 14:00 –/)).toBeTruthy();
    expect(screen.getByRole("row", { name: "Sa 12.12. 08:12 7 h 10 min 58 /min 60" })).toBeTruthy();
    expect(screen.getByText(/Nebeneinander, ohne Bewertung/)).toBeTruthy();
    expect(screen.queryByRole("heading", { level: 2, name: "Tage mit und ohne Einnahme" })).toBeNull(); // only when the server sends it
    expect(screen.getByRole("link", { name: "Einnahme notieren" }).getAttribute("href")).toBe("/medications/");
  });

  it("shows days with and without an intake only as means, never as an assessment", async () => {
    shown = {
      ...glance,
      items: [],
      tasks: "",
      meds: [],
      compare: [{ label: "Synthetol 10 mg", rows: [{ text: "Schlaf: 7 h / 6 h 40 min", days: "9 Tage mit, 5 ohne" }] }],
    };
    setBoot({ formal: true });
    show();
    expect(await screen.findByText("Für heute ist nichts geplant.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ihre Medikamente eintragen" })).toBeTruthy();
    expect(screen.getByText("(9 Tage mit, 5 ohne)")).toBeTruthy();
    expect(screen.getByText(/das ist keine Bewertung des Medikaments/)).toBeTruthy();
  });
});
