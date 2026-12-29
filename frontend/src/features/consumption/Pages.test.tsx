import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Drinks, Smoke } from "./api";
import { drinksRoute, smokefreeRoute } from "./route";

// Synthetic: two kinds of glasses, a week with entries, one evening taken from the food diary.
const drinks: Drinks = {
  day: "2026-12-12",
  today: "2026-12-12",
  title: "",
  previous: "2026-12-11",
  next: null,
  glasses: [
    { key: "beer", name: "Bier", size: "0,25 l", count: 2 },
    { key: "wine", name: "Wein", size: "0,1 l", count: 0 },
  ],
  none: false,
  weeks: [
    { span: "06.12.–12.12.", text: "60 g Alkohol" },
    { span: "29.11.–05.12.", text: "" },
  ],
  rows: [{ day: "Fr 11.12.", grams: "20 g", fddb: true, sleep: "6 h 40 min", hrv: "38 ms", resting: "62 /min" }],
  experiment: {
    text: "Vier Wochen ohne Alkohol: Vier Wochen lang keinen Alkohol trinken.",
    href: "/goals/experiments/?preset=four_weeks_dry#new-experiment",
  },
  heavy: false,
};
const smoke: Smoke = {
  today: "2026-12-12",
  stop: "01.11.2026",
  values: ["Ruhepuls: 58/min seitdem, 62/min in den vier Wochen davor"],
  cravings: "10.12. 4 · 11.12. 2",
  experiment: null,
};

const calls: { method: string; url: string; body: unknown }[] = [];
let shownDrinks: Drinks = drinks;
let shownSmoke: Smoke = smoke;

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([drinksRoute(root), smokefreeRoute(root)]),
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
  shownDrinks = drinks;
  shownSmoke = smoke;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const answer =
        request.method !== "GET"
          ? { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] }
          : request.url.includes("/alcohol")
            ? shownDrinks
            : shownSmoke;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the drinks diary", () => {
  it("notes the glasses of a day, without rating anything", async () => {
    page("/consumption/alcohol/?d=2026-12-12");
    const beer = (await screen.findByLabelText(/Bier/)) as HTMLInputElement;
    expect(beer.value).toBe("2");
    expect(screen.getByText(/Ohne Bewertung/)).toBeTruthy();
    expect(screen.getByText("keine Einträge")).toBeTruthy();
    expect(screen.getByRole("row", { name: /^Fr 11\.12\. 20 g ?fddb 6 h 40 min 38 ms 62 \/min$/ })).toBeTruthy();
    expect(screen.queryByRole("note")).toBeNull(); // counselling is named only when the server says so
    expect(screen.getByRole("link", { name: "← Tag davor" }).getAttribute("href")).toBe(
      "/consumption/alcohol/?d=2026-12-11",
    );
    expect(screen.queryByRole("link", { name: "Tag danach →" })).toBeNull(); // no day to come
    fireEvent.change(screen.getByLabelText(/Wein/), { target: { value: "1" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ day: "2026-12-12", glasses: { beer: 2, wine: 1 }, none: false });
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
  });

  it("notes a day with nothing, and names counselling without judging when the server sets it", async () => {
    shownDrinks = {
      ...drinks,
      heavy: true,
      none: true,
      title: "Freitag, 11. Dezember",
      day: "2026-12-11",
      next: "2026-12-12",
    };
    setBoot({ formal: true });
    page("/consumption/alcohol/?d=2026-12-11");
    expect(await screen.findByRole("heading", { level: 2, name: "Freitag, 11. Dezember" })).toBeTruthy();
    expect(screen.getByText("Notiert: an diesem Tag nichts.")).toBeTruthy();
    expect(screen.getByRole("note").textContent).toContain("Wenn Sie mit jemandem über Alkohol sprechen möchten");
    fireEvent.click(screen.getByRole("button", { name: "An diesem Tag nichts" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ day: "2026-12-11", glasses: {}, none: true });
  });
});

describe("smoke-free", () => {
  it("shows the course since the stop in the server's words and takes a craving in one tap", async () => {
    page("/consumption/smokefree/");
    expect(
      await screen.findByText("Dein Stopp: 01.11.2026. So haben sich deine Werte seitdem entwickelt."),
    ).toBeTruthy();
    expect(screen.getByText(smoke.values[0] ?? "")).toBeTruthy();
    expect(screen.getByText(/Dein eigener Verlauf, ohne Bewertung/)).toBeTruthy();
    expect(screen.getByText("Verlangen der letzten zwei Wochen: 10.12. 4 · 11.12. 2")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "3" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ craving: 3, cigarettes: null });
  });

  it("asks for the stop date first, which may lie in the past", async () => {
    shownSmoke = { ...smoke, stop: "", values: [], cravings: "" };
    page("/consumption/smokefree/");
    fireEvent.change(await screen.findByLabelText("Tag des Stopps"), { target: { value: "2026-11-01" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern" })[0] as HTMLElement);
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.body).toEqual({ day: "2026-11-01" });
    expect(screen.getByText("Er kann auch in der Vergangenheit liegen.")).toBeTruthy();
  });
});
