import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Plan } from "./api";
import { ShiftsPage } from "./ShiftsPage";

// Synthetic: three days, one shift of the person's own, one read from the calendar.
const plan: Plan = {
  days: [
    { day: "2026-12-07", label: "Mo 07.12.", today: false, shift: "early", calendar: false },
    { day: "2026-12-08", label: "Di 08.12.", today: true, shift: "night", calendar: true },
    { day: "2026-12-09", label: "Mi 09.12.", today: false, shift: "", calendar: false },
  ],
  shifts: [
    { key: "early", label: "Frühschicht" },
    { key: "night", label: "Nachtschicht" },
  ],
  today: "2026-12-08",
  per_shift: [{ label: "Nachtschicht", days: 12, sleep: "5 h 40 min", sunshine: "1,2 h" }],
};
const calls: { method: string; url: string; body: unknown }[] = [];
let answer: unknown = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <ShiftsPage />
    </QueryClientProvider>,
  );
}
const sent = () => calls.filter((call) => call.method !== "GET");

beforeEach(() => {
  calls.length = 0;
  answer = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      return new Response(JSON.stringify(request.method === "GET" ? plan : answer), {
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the shift plan", () => {
  it("offers a shift read from the calendar, marked, and saves the three weeks as chosen", async () => {
    show();
    const tuesday = (await screen.findByLabelText(/Di 08\.12\./)) as HTMLSelectElement;
    expect(tuesday.value).toBe("night");
    expect(screen.getByText("aus deinem Kalender")).toBeTruthy();
    expect(tuesday.closest("label")?.className).toBe("shift-day is-today");
    fireEvent.change(screen.getByLabelText(/Mi 09\.12\./), { target: { value: "early" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.body).toEqual({ days: { "2026-12-07": "early", "2026-12-08": "night", "2026-12-09": "early" } });
    expect(screen.getByRole("row", { name: "Nachtschicht 12 5 h 40 min 1,2 h" })).toBeTruthy();
  });

  it("fills in a rotation, and says what the server said when it cannot be read", async () => {
    answer = {
      saved: false,
      said: [{ level: "error", text: "Bitte den Rhythmus mit F, S, N und - schreiben.", html: false }],
    };
    show();
    fireEvent.change(await screen.findByLabelText(/Rhythmus \(F früh/), { target: { value: "xyz" } });
    fireEvent.change(screen.getByLabelText("Für wie viele Wochen"), { target: { value: "6" } });
    fireEvent.click(screen.getByRole("button", { name: "Eintragen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ pattern: "xyz", start: "2026-12-08", weeks: 6 });
    expect(await screen.findByText("Bitte den Rhythmus mit F, S, N und - schreiben.")).toBeTruthy();
  });
});
