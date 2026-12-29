import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Illness } from "./api";
import { illnessRoute } from "./route";

// Synthetic: ill since two days, a sore throat yesterday, a fever this morning.
const ill: Illness = {
  today: "2026-12-12",
  day: "2026-12-12",
  day_title: "",
  phase: { start: "2026-12-11", end: null, open: true, title: "Krank seit Fr 11.12., Tag 2" },
  groups: [
    { key: "general", label: "Allgemein", symptoms: [{ key: "fever", label: "Fieber oder Frösteln" }] },
    {
      key: "nose_throat",
      label: "Nase und Hals",
      symptoms: [
        { key: "runny", label: "Schnupfen oder verstopfte Nase" },
        { key: "sore_throat", label: "Halsschmerzen" },
      ],
    },
    { key: "chest", label: "Brust und Lunge", symptoms: [{ key: "breathless", label: "Atemnot" }] },
    { key: "stomach", label: "Magen und Darm", symptoms: [{ key: "nausea", label: "Übelkeit" }] },
  ],
  levels: [
    { key: "0", label: "keine" },
    { key: "1", label: "leicht" },
    { key: "2", label: "mittel" },
    { key: "3", label: "stark" },
  ],
  tests: [{ key: "covid_negative", label: "Corona-Test negativ" }],
  entry: { symptoms: {}, tests: [] },
  suggested: ["nose_throat"],
  temperatures: [{ text: "07:30 · 38,4 °C", fever: true }],
  course: [
    { day: "Fr 11.12.", groups: [{ key: "nose_throat", label: "Nase und Hals", level: 2 }], temperature: "" },
    { day: "Sa 12.12.", groups: [], temperature: "38,4 °C" },
  ],
  past: ["01.11.2026 – 05.11.2026 · 5 Tage · bis 38,9 °C"],
  warnings: [],
  editing: "",
  time: "",
  records: [],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Illness = ill;

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([illnessRoute(root)]),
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
  shown = ill;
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

describe("being ill", () => {
  it("offers yesterday's groups and sends only the symptoms given a strength", async () => {
    page("/ill/");
    const throat = await screen.findByRole("group", { name: "Halsschmerzen" });
    expect(screen.queryByRole("group", { name: "Atemnot" })).toBeNull(); // its group is not chosen
    fireEvent.click(within(throat).getByLabelText("mittel"));
    fireEvent.click(screen.getByLabelText("Brust und Lunge"));
    fireEvent.click(within(screen.getByRole("group", { name: "Atemnot" })).getByLabelText("leicht"));
    fireEvent.click(screen.getByRole("button", { name: "Symptome speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/illness/day");
    expect(sent()[0]?.body).toEqual({
      day: "2026-12-12",
      time: "",
      entry: "",
      symptoms: { sore_throat: 2, breathless: 1 },
      tests: [],
    });
  });

  it("asks for a strength before sending nothing", async () => {
    page("/ill/");
    fireEvent.click(await screen.findByRole("button", { name: "Symptome speichern" }));
    expect(await screen.findByText(/mindestens einem Symptom/)).toBeTruthy();
    expect(sent()).toEqual([]);
  });

  it("notes a temperature, shows fever and the course, and ends the phase", async () => {
    page("/ill/");
    expect(await screen.findByText("Krank seit Fr 11.12., Tag 2")).toBeTruthy();
    expect(screen.getByText("Fieber")).toBeTruthy();
    expect(screen.getByRole("row", { name: "Fr 11.12. – 2 – – –" })).toBeTruthy();
    expect(screen.getByText(ill.past[0] ?? "")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Temperatur in °C"), { target: { value: "38,1" } });
    fireEvent.change(screen.getByLabelText("Uhrzeit"), { target: { value: "18:00" } });
    fireEvent.click(screen.getByRole("button", { name: "Temperatur speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ day: "2026-12-12", temperature: "38,1", time: "18:00", replace: "" });
    fireEvent.click(screen.getByRole("button", { name: "Wieder gesund" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.body).toEqual({ day: "2026-12-12", start: "", action: "end" });
  });

  it("says when to see a doctor, and starts a phase when there is none", async () => {
    shown = {
      ...ill,
      phase: null,
      course: [],
      suggested: [],
      warnings: ["Seit drei Tagen Fieber: ärztlich abklären lassen."],
    };
    setBoot({ formal: true });
    page("/ill/");
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByText(/Seit drei Tagen Fieber/)).toBeTruthy();
    expect(screen.getByText(/Gerade sind Sie nicht als krank eingetragen/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Ich bin krank" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ day: "2026-12-12", start: "", action: "start" });
  });

  it("removes a phase only after asking", async () => {
    page("/ill/");
    fireEvent.click(await screen.findByRole("button", { name: "Diese Krankheitsphase entfernen" }));
    expect(sent()).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "Ja, entfernen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ day: "", start: "2026-12-11", action: "remove" });
  });

  it("lists every entry to change or delete; a device's temperature only shows (request, 2026-12-13", async () => {
    shown = {
      ...ill,
      records: [
        {
          kind: "symptoms",
          id: "e1",
          day: "2026-12-12",
          label: "Sa 12.12.",
          at: "08:30",
          text: "Niesen: stark",
          fever: false,
          value: "",
        },
        {
          kind: "temperature",
          id: "77",
          day: "2026-12-12",
          label: "Sa 12.12.",
          at: "07:58",
          text: "36,4 °C",
          fever: false,
          value: "36,4",
        },
        {
          kind: "temperature",
          id: "",
          day: "2026-12-11",
          label: "Fr 11.12.",
          at: "03:00",
          text: "37,0 °C",
          fever: false,
          value: "37,0",
        },
      ],
    };
    const router = page("/ill/");
    expect(await screen.findByText("Niesen: stark")).toBeTruthy();
    expect(screen.getAllByRole("button", { name: "Löschen" })).toHaveLength(2); // not the device's
    expect(screen.getByText(/vom Gerät/)).toBeTruthy();
    fireEvent.click(screen.getAllByRole("button", { name: "Löschen" })[1] as HTMLElement);
    fireEvent.click(screen.getByRole("button", { name: "Ja, löschen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("DELETE");
    expect(sent()[0]?.url).toContain("/api/v1/illness/entry/77?kind=temperature");
    fireEvent.click(screen.getAllByRole("button", { name: "Ändern" })[0] as HTMLElement);
    await waitFor(() => expect(router.state.location.search).toEqual({ d: "2026-12-12", e: "e1" }));
  });
});
