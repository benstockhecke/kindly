import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Entry, Today } from "./api";
import { diaryDayRoute, diaryMonthRoute, diaryRoute, diaryWeekRoute } from "./route";

// Synthetic: mood and tension as sliders, one moment of today with a note, a look back already given.
const moment: Entry = {
  key: "moment-00000000-0000-4000-8000-000000000001",
  review: false,
  time: "09:30",
  ratings: [
    { label: "Stimmung", value: "60", quiet: false },
    { label: "Drang", value: "2", quiet: true },
  ],
  no_urges: false,
  skills: ["Kaltes Wasser"],
  helped: "hat etwas geholfen",
  emotions: ["froh"],
  context: ["Arbeit oder Studium"],
  unreadable: false,
  answers: [{ label: "Was war gut", value: "Synthetic walk" }],
  note: "Erste Zeile\nZweite Zeile",
};
const scale = (key: string, text: string, value: number | null = null) => ({
  key,
  text,
  low: "niedrig",
  high: "hoch",
  examples: { "70": "Beispiel bei 70" },
  value,
});
const today: Today = {
  today: "2026-12-11",
  now: "2026-12-11T19:05",
  evening: true,
  moment_scales: [scale("general.mood", "Stimmung"), scale("tension.tension", "Anspannung")],
  day_scales: [scale("general.mood_day", "Stimmung des Tages", 55)],
  day_levels: [
    {
      key: "tension.urge_selfharm",
      text: "Drang, mich zu verletzen",
      yesno: false,
      low: "gar nicht",
      high: "sehr stark",
      maximum: 5,
      value: null,
    },
    { key: "tension.selfharm", text: "Selbstverletzung", yesno: true, low: "", high: "", maximum: 1, value: 0 },
  ],
  day_texts: [{ key: "general.good", text: "Was war heute gut?", value: "Synthetic good" }],
  day_note: "",
  reviewed: true,
  day_skills: ["own-1"],
  day_helped: 2,
  emotions: [{ name: "angenehm und aktiviert", words: [{ key: "joyful", label: "froh" }] }],
  context: [{ key: "work", label: "Arbeit oder Studium" }],
  skills: [{ name: "Hohe Anspannung", words: [{ key: "own-1", label: "Kaltes Wasser" }] }],
  todays: [moment],
  help: '<aside class="help-line">Telefonseelsorge <a href="tel:08001110111">0800 111 0 111</a></aside>',
};
const month = {
  title: "Dezember 2026",
  weeks: [
    [
      {
        day: "2026-11-30",
        label: "30. Nov.",
        inside: false,
        today: false,
        future: false,
        mood: null,
        energy: null,
        tension: null,
        marks: "",
      },
      {
        day: "2026-12-11",
        label: "11.",
        inside: true,
        today: true,
        future: false,
        mood: 60,
        energy: null,
        tension: 80,
        marks: "2 Momentaufnahmen · Rückblick · ✎",
      },
      {
        day: "2026-12-12",
        label: "12.",
        inside: true,
        today: false,
        future: true,
        mood: null,
        energy: null,
        tension: null,
        marks: "",
      },
    ],
  ],
  weekdays: ["Montag", "Dienstag", "Mittwoch"],
  previous: { month: "2026-11", name: "November" },
  following: null,
  this_month: true,
};
const day = {
  day: "2026-12-10",
  title: "Donnerstag, 10. Dezember 2026",
  month: "2026-12",
  entries: [
    {
      ...moment,
      key: "day-2026-12-10",
      review: true,
      time: "",
      ratings: [],
      skills: [],
      helped: "",
      emotions: [],
      context: [],
      answers: [],
      note: "",
      no_urges: true,
    },
  ],
  previous: { day: "2026-12-09", label: "9.12." },
  following: { day: "2026-12-11", label: "11.12." },
  is_today: false,
};
const week = {
  offset: -1,
  title: "Wochenkarte 30.11.–6.12.2026",
  mood: 58,
  instability: null,
  moments: 4,
  days: ["Mo 30.11.", "Di 1.12."],
  rows: [
    { label: "Stimmung", cells: ["60", ""], context: false },
    { label: "Schlafdauer", cells: ["7,5", "6"], context: true },
  ],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let outcome: unknown = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([diaryRoute(root), diaryMonthRoute(root), diaryDayRoute(root), diaryWeekRoute(root)]),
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
  outcome = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" || request.method === "DELETE" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const path = new URL(request.url).pathname;
      const answer =
        request.method !== "GET"
          ? outcome
          : path.endsWith("/month")
            ? month
            : path.includes("/day/")
              ? day
              : path.endsWith("/week")
                ? week
                : today;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the diary: today", () => {
  it("sends a moment with only the sliders that were touched, and shows the server's pointer", async () => {
    outcome = {
      saved: true,
      said: [
        { level: "success", text: "Gespeichert.", html: false },
        { level: "info", text: "Deine Skills für hohe Anspannung: Kaltes Wasser.", html: false },
      ],
    };
    page("/mind/diary/");
    const tension = (await screen.findByLabelText("Anspannung")) as HTMLInputElement;
    expect(tension.getAttribute("aria-valuetext")).toBe("noch nichts gewählt");
    fireEvent.change(tension, { target: { value: "70" } });
    expect(screen.getByText("Beispiel bei 70")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("froh"));
    fireEvent.click(screen.getAllByLabelText("Kaltes Wasser")[0] as HTMLElement);
    fireEvent.click(screen.getAllByLabelText("etwas")[0] as HTMLElement);
    fireEvent.change(screen.getAllByLabelText("Notiz (optional, nur für dich)")[0] as HTMLElement, {
      target: { value: "Synthetic note" },
    });
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern" })[0] as HTMLElement);
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/mind/moment");
    expect(sent()[0]?.body).toEqual({
      ratings: { "tension.tension": 70 },
      emotions: ["joyful"],
      context: [],
      skills: ["own-1"],
      helped: 1,
      note: "Synthetic note",
      at: "",
    });
    expect(await screen.findByText("Deine Skills für hohe Anspannung: Kaltes Wasser.")).toBeTruthy();
    // the form starts anew
    await waitFor(() =>
      expect((screen.getByLabelText("Anspannung") as HTMLInputElement).getAttribute("aria-valuetext")).toBe(
        "noch nichts gewählt",
      ),
    );
  });

  it("shows today's entries with urges plainly, the note as written, and always the line to help", async () => {
    page("/mind/diary/");
    const entry = within((await screen.findByText("09:30")).closest("li") as HTMLElement);
    expect(entry.getByText("Drang").className).toContain("diary-rating--quiet");
    expect(entry.getByText("· hat etwas geholfen")).toBeTruthy();
    expect(entry.getByText("Erste Zeile").parentElement?.querySelectorAll("br").length).toBe(1);
    expect(screen.getByRole("link", { name: "0800 111 0 111" })).toBeTruthy();
    fireEvent.click(entry.getByRole("button", { name: "Löschen: 09:30" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("DELETE");
    expect(sent()[0]?.url).toContain(`/api/v1/mind/entries/${moment.key}`);
  });

  it("opens the look back with what was answered and saves sliders, urges and texts together", async () => {
    page("/mind/diary/?review=1");
    const mood = (await screen.findByLabelText("Stimmung des Tages")) as HTMLInputElement;
    expect((document.getElementById("review") as HTMLDetailsElement).open).toBe(true);
    expect(mood.value).toBe("55");
    expect(screen.getByText("✓ für heute erledigt; aufklappen zum Ändern")).toBeTruthy();
    expect(screen.getByText(/Jede Antwort ist freiwillig/)).toBeTruthy();
    const urge = within(screen.getByRole("radiogroup", { name: "Drang, mich zu verletzen" }));
    expect(urge.getAllByRole("radio").length).toBe(6);
    fireEvent.click(urge.getByLabelText("3"));
    expect(
      (within(screen.getByRole("radiogroup", { name: "Selbstverletzung" })).getByLabelText("nein") as HTMLInputElement)
        .checked,
    ).toBe(true);
    fireEvent.change(screen.getByLabelText("Was war heute gut?"), { target: { value: "Synthetic better" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern" })[1] as HTMLElement);
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.body).toEqual({
      day: "2026-12-11",
      ratings: { "general.mood_day": 55, "tension.urge_selfharm": 3, "tension.selfharm": 0 },
      texts: { "general.good": "Synthetic better" },
      skills: ["own-1"],
      helped: 2,
      note: "",
    });
  });

  it("keeps what was typed when the server refuses", async () => {
    outcome = {
      saved: false,
      said: [{ level: "error", text: "Bewege einen Regler oder schreibe zuerst etwas.", html: false }],
    };
    setBoot({ formal: true });
    page("/mind/diary/");
    expect(await screen.findByRole("heading", { level: 2, name: "Wie geht es Ihnen gerade?" })).toBeTruthy();
    fireEvent.click(screen.getByLabelText("froh"));
    fireEvent.click(screen.getAllByRole("button", { name: "Speichern" })[0] as HTMLElement);
    expect(await screen.findByText("Bewege einen Regler oder schreibe zuerst etwas.")).toBeTruthy();
    expect((screen.getByLabelText("froh") as HTMLInputElement).checked).toBe(true);
  });
});

describe("the diary: course", () => {
  it("shows the month: days with what was entered link to the day, days to come do not", async () => {
    page("/mind/diary/history/?m=2026-12");
    expect(await screen.findByRole("heading", { level: 2, name: "Dezember 2026" })).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?m=2026-12");
    const link = screen.getByRole("link", { name: /^11\./ });
    expect(link.getAttribute("href")).toBe("/mind/diary/day/2026-12-11/");
    expect(within(link).getByText("80")).toBeTruthy();
    expect(within(link).queryByText("Energie")).toBeNull(); // nothing entered: nothing shown
    expect(within(link).getByText("2 Momentaufnahmen · Rückblick · ✎")).toBeTruthy();
    expect(screen.getByText("12.").closest("a")).toBeNull();
    expect(screen.getByRole("link", { name: "← November" }).getAttribute("href")).toBe(
      "/mind/diary/history/?m=2026-11",
    );
    expect(screen.queryByRole("link", { name: "Dieser Monat" })).toBeNull();
  });

  it("shows one day and deletes an entry there", async () => {
    page("/mind/diary/day/2026-12-10/");
    expect(await screen.findByRole("heading", { level: 2, name: "Donnerstag, 10. Dezember 2026" })).toBeTruthy();
    expect(screen.getByText("kein Drang")).toBeTruthy();
    expect(screen.getByRole("link", { name: "11.12. →" }).getAttribute("href")).toBe("/mind/diary/day/2026-12-11/");
    expect(screen.getByRole("link", { name: "Monat" }).getAttribute("href")).toBe("/mind/diary/history/?m=2026-12");
    expect(screen.queryByRole("link", { name: "Etwas für heute eintragen" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Löschen: Rückblick" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/mind/entries/day-2026-12-10");
  });

  it("shows the weekly card: empty cells stay empty, and who sees it is said", async () => {
    page("/mind/diary/week/?w=-1");
    expect(await screen.findByRole("heading", { level: 1, name: "Wochenkarte 30.11.–6.12.2026" })).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?w=-1");
    const mood = within(screen.getByRole("row", { name: /^Stimmung/ })).getAllByRole("cell");
    expect(mood.map((cell) => cell.textContent)).toEqual(["60", ""]);
    expect(screen.getByRole("row", { name: /^Schlafdauer/ }).className).toBe("week-context");
    expect(screen.queryByText("Schwankung zwischen Einträgen")).toBeNull(); // too few entries to say
    expect(screen.getByText(/Notizen werden nie geteilt/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "← Woche davor" }).getAttribute("href")).toBe("/mind/diary/week/?w=-2");
    expect(screen.getByRole("link", { name: "Woche danach →" }).getAttribute("href")).toBe("/mind/diary/week/");
  });
});
