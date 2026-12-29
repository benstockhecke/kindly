import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Theme } from "./api";
import { ThemePage } from "./ThemePage";

// Synthetic: the topic "fitness" with a check-in, one value with a small line, what was done, a tool, a preset.
const theme: Theme = {
  title: "Fitness",
  checkin: [
    { key: "general.mood", text: "Wie fühlst du dich gerade?", low: "sehr schlecht", high: "sehr gut", examples: {} },
  ],
  diary: "/mind/diary/",
  entry: { label: "Eintragen", href: "/mind/diary/" },
  good_today: {
    feel: null,
    feelings: [
      { value: 1, label: "müde" },
      { value: 3, label: "gut" },
    ],
    options: [],
    reasons: "",
    differs: false,
  },
  has_numbers: true,
  numbers: [
    {
      name: "Schlafdauer",
      href: "/values/value/loinc:93832-4/",
      value: "7 h 10 min",
      before: "↑ vier Wochen davor: 6 h 50 min",
      line: "0,20 48,12 96,6",
      dots: [],
    },
  ],
  recent: [{ icon: "smile", day: "Sa 12.12.", text: "Stimmung 60" }],
  tools: [{ title: "Trainings", text: "Was du gemacht hast", icon: "dumbbell", href: "/values/trainings/" }],
  presets: [{ label: "Täglich 20 Minuten gehen", href: "/goals/experiments/?preset=walk" }],
};
const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Theme = theme;

function show() {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <ThemePage name="fitness" />
    </QueryClientProvider>,
  );
}
const sent = () => calls.filter((call) => call.method !== "GET");

beforeEach(() => {
  calls.length = 0;
  shown = theme;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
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

describe("the page of one topic", () => {
  it("asks first how the person is, then shows where they stand and what they did", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 1, name: "Fitness" })).toBeTruthy();
    expect(calls[0]?.url).toContain("/api/v1/home/topics/fitness");
    expect(screen.getByRole("link", { name: "Schlafdauer" }).getAttribute("href")).toBe("/values/value/loinc:93832-4/");
    expect(screen.getByText("↑ vier Wochen davor: 6 h 50 min")).toBeTruthy();
    expect(document.querySelector(".theme-spark polyline")?.getAttribute("points")).toBe("0,20 48,12 96,6");
    expect(screen.getByText("Stimmung 60", { exact: false })).toBeTruthy();
    expect(screen.getByRole("link", { name: /Trainings/ }).getAttribute("href")).toBe("/values/trainings/");
    expect(screen.getByRole("link", { name: "Täglich 20 Minuten gehen" })).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Wie fühlst du dich gerade?"), { target: { value: "65" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/mind/moment");
    expect(sent()[0]?.body).toEqual({ ratings: { "general.mood": 65 } });
  });

  it("takes the own answer before the numbers, and gives options, not instructions", async () => {
    show();
    expect(await screen.findByText(/Deine eigene Antwort kommt zuerst/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "müde" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/health/training-feel");
    expect(sent()[0]?.body).toEqual({ feel: 1 });
  });

  it("shows the options with their reasons once asked, and says when feeling and measurements differ", async () => {
    shown = {
      ...theme,
      checkin: [],
      numbers: [],
      recent: [],
      good_today: {
        feel: 1,
        feelings: theme.good_today?.feelings ?? [],
        options: [{ title: "Pause", text: "Heute ruhen ist auch Training." }],
        reasons: "Du hast kürzer geschlafen als sonst.",
        differs: true,
      },
    };
    setBoot({ formal: true });
    show();
    expect(await screen.findByText("Heute ruhen ist auch Training.", { exact: false })).toBeTruthy();
    expect(screen.getByRole("button", { name: "müde" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByText(/Was Sie fühlen, zählt zuerst/)).toBeTruthy();
    expect(screen.getByText(/Möglichkeiten, keine Anweisungen/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Eintragen" }).getAttribute("href")).toBe("/mind/diary/"); // no check-in: the way to enter
    expect(screen.getByText(/Beispiel, nicht Ihre Daten/)).toBeTruthy(); // no values yet: what it will look like
    expect(screen.getByText("In den letzten zwei Wochen noch nichts. Ein erster kleiner Eintrag reicht.")).toBeTruthy();
  });
});
