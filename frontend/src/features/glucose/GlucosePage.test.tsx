import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Course } from "./api";
import { GlucosePage } from "./GlucosePage";

// Synthetic: two days from the sensor, sleep known, no training or meals.
const course: Course = {
  rows: [
    {
      day: "Sa 12.12.",
      mean: "128 mg/dL",
      range: "82–190",
      inside: "71 %",
      sleep: "7 h 10 min",
      training: "–",
      energy: "–",
    },
    { day: "Fr 11.12.", mean: "–", range: "–", inside: "–", sleep: "–", training: "–", energy: "–" },
  ],
  low: "70",
  high: "180",
  shown: ["sleep"],
};
const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Course = course;

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <GlucosePage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  calls.length = 0;
  shown = course;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const answer =
        request.method === "GET"
          ? shown
          : {
              saved: false,
              said: [{ level: "error", text: "Bitte einen Bereich zwischen 40 und 400 mg/dL angeben.", html: false }],
            };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the glucose course", () => {
  it("shows the person's own values with only the columns that have any, and gives no advice", async () => {
    show();
    expect(await screen.findByRole("row", { name: "Sa 12.12. 128 mg/dL 82–190 71 % 7 h 10 min" })).toBeTruthy();
    expect(
      screen.getByText(/keine Hinweise zu Insulin oder Korrekturen, keine Warnungen, keine Vorhersagen/),
    ).toBeTruthy();
    expect(screen.getByRole("columnheader", { name: "In deinem Bereich" })).toBeTruthy();
    expect(screen.queryByRole("columnheader", { name: "Training" })).toBeNull();
    expect(screen.getByText(/kindly schlägt keinen Bereich vor/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("von (mg/dL)"), { target: { value: "500" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(calls.filter((call) => call.method === "PUT").length).toBe(1));
    expect(calls.find((call) => call.method === "PUT")?.body).toEqual({ low: "500", high: "180" });
    expect(await screen.findByText("Bitte einen Bereich zwischen 40 und 400 mg/dL angeben.")).toBeTruthy();
  });

  it("has no column for the range while none is set", async () => {
    shown = { ...course, low: "", high: "", shown: [] };
    setBoot({ formal: true });
    show();
    expect(await screen.findByRole("heading", { level: 2, name: "Ihr eigener Zielbereich" })).toBeTruthy();
    expect(screen.queryByRole("columnheader", { name: "In Ihrem Bereich" })).toBeNull();
    expect(screen.queryByRole("columnheader", { name: "Schlaf" })).toBeNull();
  });
});
