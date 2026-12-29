import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { TrainingList } from "./api";
import { TrainingsPage } from "./TrainingsPage";

// Synthetic: one training recorded by Hevy (record 1) and the watch (record 2), and a single one before it.
const list: TrainingList = {
  method: { name: "Überlappung", version: 1 },
  load: {
    fitness: 41.25,
    fatigue: 55,
    form: -13.8,
    words: "Du bist im Training: Ermüdung über Fitness, wie es im Aufbau sein soll.",
    by_minutes: true,
    chart: { width: 600, height: 120, ctl: "0.0,100.0 600.0,20.0", atl: "0.0,110.0 600.0,10.0" },
  },
  trainings: [
    {
      start: "2026-12-10T17:00:00Z",
      linked: true,
      records: [1, 2],
      parts: [
        {
          source: "Garmin",
          activity: "Krafttraining",
          values: [{ name: "Dauer", value: 65, unit: "min", decimals: 0, duration: 1, clock: null }],
        },
        { source: "Hevy", activity: "", values: [] },
      ],
      members: [
        { record: 1, source: "Hevy", start: "2026-12-10T17:00:00Z", end: "2026-12-10T18:05:00Z" },
        { record: 2, source: "Garmin", start: "2026-12-10T17:02:00Z", end: "2026-12-10T18:04:00Z" },
      ],
      join_with: null,
    },
    {
      start: "2026-12-09T06:30:00Z",
      linked: false,
      records: [3],
      parts: [
        {
          source: "Garmin",
          activity: "Laufen",
          values: [{ name: "Distanz", value: 8.42, unit: "km", decimals: 1, duration: null, clock: null }],
        },
      ],
      members: [{ record: 3, source: "Garmin", start: "2026-12-09T06:30:00Z", end: "2026-12-09T07:20:00Z" }],
      join_with: null,
    },
  ],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let served: TrainingList = list;

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <TrainingsPage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  calls.length = 0;
  served = list;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const body = request.method === "POST" ? await request.clone().json() : null;
      calls.push({ method: request.method, url: request.url, body });
      const answer = request.method === "POST" ? { done: true } : served;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("trainings", () => {
  it("shows the load with the server's sentence and the curve it drew", async () => {
    show();
    expect(await screen.findByText(/Ermüdung über Fitness, wie es im Aufbau sein soll/)).toBeTruthy();
    expect(screen.getByText("41,3")).toBeTruthy(); // one decimal, German sign
    expect(screen.getByText("-13,8")).toBeTruthy();
    expect(screen.getByText("Form")).toBeTruthy();
    const chart = screen.getByRole("img", { name: "Fitness und Ermüdung über 90 Tage" });
    expect(chart.querySelector("polyline.load-ctl")?.getAttribute("points")).toBe("0.0,100.0 600.0,20.0");
    expect(screen.getByText(/Gemessen in Trainingsminuten/)).toBeTruthy();
  });

  it("shows each training in the person's time zone with its values per source", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 2, name: /10\.12\.2026 18:00/ })).toBeTruthy(); // Berlin
    expect(screen.getByText("mehrere Datenquellen")).toBeTruthy();
    expect(screen.getByText("· Krafttraining", { exact: false })).toBeTruthy();
    expect(screen.getByText("Dauer: 1 h 5 min")).toBeTruthy();
    expect(screen.getByText("Distanz: 8,4 km")).toBeTruthy();
    expect(screen.getAllByText("Korrigieren").length).toBe(1); // only where there is something to correct
    expect(document.title).toBe("Trainings · kindly");
  });

  it("takes a recording out of its training and says so", async () => {
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Herausnehmen: Hevy 18:00–19:05" }));
    expect(await screen.findByText("Die Aufzeichnung wird ab jetzt für sich gezeigt.")).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.url).toContain("/api/v1/health/trainings/separate");
    expect(post?.body).toEqual({ record: 1, members: [1, 2] });
    await waitFor(() => expect(calls.filter((call) => call.method === "GET").length).toBe(2));
  });

  it("says so when there are no trainings, without a load", async () => {
    served = { ...list, load: null, trainings: [] };
    show();
    expect(await screen.findByText("Noch keine Trainings.")).toBeTruthy();
    expect(screen.queryByText("Trainingsbelastung")).toBeNull();
  });
});
