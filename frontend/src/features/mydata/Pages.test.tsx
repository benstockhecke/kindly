import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Habits, Journal, MealsDay } from "./api";
import { EntriesPage } from "./EntriesPage";
import { HabitsPage } from "./HabitsPage";
import { MealsPage } from "./MealsPage";

const asked: string[] = [];
let answer: (url: string) => unknown = () => ({});

function show(page: ReactNode, search = "") {
  window.history.replaceState(null, "", `/values/x/${search}`);
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{page}</QueryClientProvider>);
}

beforeEach(() => {
  asked.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      asked.push(request.url);
      return new Response(JSON.stringify(answer(request.url)), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("habits", () => {
  const habits: Habits = {
    connected: true,
    days: ["2026-12-09", "2026-12-10"],
    habits: [
      {
        name: "Meditieren",
        bad: false,
        meta: ["an 21 von 30 Tagen eingehalten", "Ruhe"],
        days: [
          { day: "2026-12-09", status: "completed" },
          { day: "2026-12-10", status: "failed" },
        ],
      },
      {
        name: "Kein Zucker",
        bad: true,
        meta: [],
        days: [
          { day: "2026-12-09", status: "skipped" },
          { day: "2026-12-10", status: "" },
        ],
      },
    ],
    connect: "/sources/habitify/",
  };

  it("shows each habit over the days, in signs and in words for screen readers", async () => {
    answer = () => habits;
    show(<HabitsPage />);
    expect(await screen.findByText("Meditieren")).toBeTruthy();
    expect(screen.getByText("an 21 von 30 Tagen eingehalten · Ruhe")).toBeTruthy();
    expect(screen.getByText("(ablegen)", { exact: false })).toBeTruthy();
    expect(screen.getByTitle("Mittwoch, 9. Dezember").textContent).toBe("Mi9");
    const cells = document.querySelectorAll("td.habit-cell");
    expect([...cells].map((cell) => cell.className.replace("habit-cell habit-cell--", ""))).toEqual([
      "completed",
      "failed",
      "skipped",
      "none",
    ]);
    expect(cells[0]?.textContent).toBe("✓eingehalten");
    expect(cells[3]?.textContent).toBe("nicht fällig");
    expect(document.body.textContent).not.toMatch(/%|Serie/); // no percentages, no streaks (ADR-0110)
  });

  it("says where habits come from when there are none", async () => {
    answer = () => ({ ...habits, habits: [], connected: false });
    show(<HabitsPage />);
    expect(await screen.findByRole("link", { name: "Habitify verbinden" })).toBeTruthy();
    setBoot({ formal: true });
    answer = () => ({ ...habits, habits: [] });
    show(<HabitsPage />);
    expect(await screen.findByText(/Ihre Gewohnheiten erscheinen nach dem ersten Abruf/)).toBeTruthy();
  });
});

describe("meals", () => {
  const day: MealsDay = {
    day: "2026-12-10",
    previous: "2026-12-09",
    next: "2026-12-11",
    meals: [
      {
        name: "Frühstück",
        kcal: 420.4,
        fat: 12.2,
        carbs: 55,
        protein: 18,
        entries: [
          { name: "Haferflocken", amount: "60 g", time: "07:30", kcal: 222, fat: 4.26, carbs: 35.1, protein: null },
        ],
      },
      { name: "", kcal: 80, fat: 0, carbs: 20, protein: 1, entries: [] },
    ],
    totals: { kcal: 500.4, fat: 12.2, carbs: 75, protein: 19 },
    nutrients: {
      coverage: 27,
      entries: 2,
      groups: [{ group: "Vitamine", open: true, rows: [{ name: "Vitamin C", shown: "53", unit: "mg" }] }],
      matched: [{ entry: "Zitrone", food: "Zitrone roh", grams: 100, ciqual: true }],
    },
  };

  it("shows the meals of the day and the estimated nutrients, marked as estimates", async () => {
    answer = () => day;
    show(<MealsPage />, "?d=2026-12-10");
    expect(await screen.findByRole("heading", { level: 2, name: "Donnerstag, 10. Dezember 2026" })).toBeTruthy();
    expect(asked[0]).toContain("/api/v1/health/meals/2026-12-10");
    const rows = [...document.querySelectorAll("table.meals tbody tr")].map((row) =>
      [...row.children].map((cell) => cell.textContent),
    );
    expect(rows[0]).toEqual(["Frühstück", "420", "12", "55", "18"]);
    expect(rows[1]).toEqual(["07:30 60 g Haferflocken", "222", "4,3", "35,1", ""]); // nothing where nothing is known
    expect(rows[2]?.[0]).toBe("Ohne Mahlzeit");
    expect(rows[3]).toEqual(["Tag", "500", "12", "75", "19"]);
    expect(screen.getByText(/Geschätzt aus Nährwerttabellen für 27 % der Energie/)).toBeTruthy();
    expect(screen.getByText("53 mg")).toBeTruthy();
    expect(screen.getByText("Zitrone → Zitrone roh", { exact: false }).textContent).toContain("(100 g, Ciqual)");
    expect(screen.getByText(/werden später noch einmal angesehen/)).toBeTruthy(); // 1 of 2 entries placed
    expect(screen.getByText(/Max Rubner-Institut.*Schätzungen, keine Messungen/)).toBeTruthy();
  });

  it("changes the day without loading a page and says so when a day has no entries", async () => {
    answer = (url) =>
      url.includes("2026-12-09")
        ? { ...day, day: "2026-12-09", previous: "2026-12-08", meals: [], totals: null, nutrients: null }
        : day;
    show(<MealsPage />, "?d=2026-12-10");
    fireEvent.click(await screen.findByRole("button", { name: "Vorheriger Tag" }));
    expect(await screen.findByText(/Keine Einträge im Ernährungstagebuch für diesen Tag/)).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "Mittwoch, 9. Dezember 2026" })).toBeTruthy();
    expect(window.location.search).toBe("?d=2026-12-10"); // the address stays
  });
});

describe("all entries", () => {
  const journal: Journal = {
    start: "2026-11-27",
    end: "2026-12-10",
    older: "2026-11-26",
    today: "2026-12-10",
    kind: null,
    kinds: [
      { key: "values", label: "Messwerte" },
      { key: "exercise", label: "Übungen" },
    ],
    days: [
      {
        day: "2026-12-10",
        rows: [
          {
            kind: "values",
            label: "Messwerte",
            icon: "heart-pulse",
            time: "07:31",
            text: "Ruhepuls 57",
            href: "/values/own/",
          },
          { kind: "exercise", label: "Übungen", icon: "wind", time: null, text: "Langsam atmen", href: null },
        ],
      },
      {
        day: "2026-12-09",
        rows: [
          { kind: "values", label: "Messwerte", icon: "heart-pulse", time: "08:00", text: "Gewicht 81", href: null },
        ],
      },
    ],
  };

  it("lists the days, newest first, each entry with its way to where it can be changed", async () => {
    answer = () => journal;
    show(<EntriesPage />);
    expect(await screen.findByRole("heading", { level: 2, name: "Heute" })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "Mittwoch, 9. Dezember" })).toBeTruthy();
    expect(screen.getByRole("link", { name: /07:31 · Messwerte.*Ruhepuls 57/ }).getAttribute("href")).toBe(
      "/values/own/",
    );
    expect(screen.getByText("Langsam atmen").closest("a")).toBeNull();
    expect(screen.getByRole("button", { name: "Alle" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("filters by kind and goes to older entries, asking the server", async () => {
    answer = (url) => (url.includes("kind=exercise") ? { ...journal, kind: "exercise", days: [] } : journal);
    show(<EntriesPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Übungen" }));
    expect(await screen.findByText("Keine Einträge zwischen 27. November und 10. Dezember.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Übungen" }).getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Ältere Einträge →" }));
    await waitFor(() =>
      expect(asked.some((url) => url.includes("until=2026-11-26") && url.includes("kind=exercise"))).toBe(true),
    );
  });

  it("opens with the kind a link asks for", async () => {
    answer = () => journal;
    show(<EntriesPage />, "?kind=exercise");
    await screen.findByRole("heading", { level: 1, name: "Alle Einträge" });
    await waitFor(() => expect(asked[0]).toContain("kind=exercise"));
  });
});
