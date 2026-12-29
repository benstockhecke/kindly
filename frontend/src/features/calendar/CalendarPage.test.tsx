import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import { addDays, clock, type Day, type Item, type Week } from "./api";
import { calendarRoute, readSearch } from "./route";

// Synthetic: a week with a therapy appointment, a weekly routine beside it, a suggestion, an all-day entry and
// an appointment of another calendar.
const item = (more: Partial<Item>): Item => ({
  uid: "00000000-0000-4000-8000-000000000001",
  title: "Therapie",
  note: "",
  kind: "appointment",
  meta: "Termin",
  time: "09:00–10:00",
  start: "09:00",
  end: "10:00",
  weekly: false,
  status: "planned",
  own: true,
  editable: true,
  entry_day: "2026-12-09",
  ics: "/calendar/00000000-0000-4000-8000-000000000001.ics",
  rate: "",
  begin: 540,
  finish: 600,
  lane: 0,
  lanes: 2,
  ...more,
});
const therapy = item({});
const walk = item({
  uid: "00000000-0000-4000-8000-000000000002",
  title: "Spaziergang",
  kind: "routine",
  meta: "Routine · wöchentlich",
  time: "09:30",
  start: "09:30",
  end: "",
  weekly: true,
  entry_day: "2026-11-04",
  begin: 570,
  finish: 600,
  lane: 1,
});
const offer = item({
  uid: "00000000-0000-4000-8000-000000000003",
  title: "Atemübung",
  meta: "Aktivität · vorgeschlagen von Dr. Synthetic",
  status: "suggested",
  editable: false,
  ics: "",
  time: "18:00",
  start: "18:00",
  end: "",
  begin: 1080,
  finish: 1110,
  lanes: 1,
});
const birthday = item({
  uid: "00000000-0000-4000-8000-000000000004",
  title: "Geburtstag",
  meta: "Sonstiges",
  time: "",
  start: "",
  end: "",
  begin: null,
  finish: null,
  lanes: 1,
});
const foreign = item({
  uid: null,
  title: "Zahnarzt",
  kind: "calendar",
  meta: "Synthetic Kalender · Praxis",
  own: false,
  editable: false,
  ics: "",
  entry_day: null,
  time: "23:00–23:30",
  start: "23:00",
  end: "23:30",
  begin: 1380,
  finish: 1410,
  lanes: 1,
});
const names = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"];
const days: Day[] = names.map((weekday, n) => ({
  day: addDays("2026-12-07", n),
  today: n === 4,
  weekday,
  short: weekday.slice(0, 2),
  number: 7 + n,
  label: `${7 + n}.12.`,
  long: `${weekday}, ${7 + n}. Dezember 2026`,
  items: n === 2 ? [birthday, therapy, walk, offer] : n === 4 ? [foreign] : [],
}));
const week: Week = {
  offset: 0,
  today: "2026-12-11",
  title: "7. Dezember – 13. Dezember 2026",
  week: 50,
  days,
  now: 600,
  first: 360,
  last: 1320,
  kinds: [
    { key: "appointment", label: "Termin" },
    { key: "other", label: "Sonstiges" },
  ],
  suggested: 1,
  writers: [{ name: "Synthetic Kalender", connected: false, url: "/sources/synthetic/" }],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let outcome: unknown = { saved: true, said: [{ level: "success", text: "Eingetragen.", html: false }] };

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([calendarRoute(root)]),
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
const fetched = () =>
  calls
    .filter((call) => call.method === "GET" && !call.url.includes("/load-rules"))
    .map((call) => new URL(call.url).search);
const row = (title: string) =>
  within(screen.getByText(title, { selector: ".plan-title" }).closest("li") as HTMLElement);

beforeEach(() => {
  calls.length = 0;
  outcome = { saved: true, said: [{ level: "success", text: "Eingetragen.", html: false }] };
  window.localStorage.clear();
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      return new Response(JSON.stringify(request.method === "GET" ? week : outcome), {
        headers: { "Content-Type": "application/json" },
      });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the calendar", () => {
  it("reads the address strictly", () => {
    expect(readSearch({ view: "day", w: "3", d: "2026-12-09" })).toEqual({ view: "day", w: 3, d: "2026-12-09" });
    expect(readSearch({ view: "month", w: "x", d: "tomorrow" })).toEqual({});
    expect(readSearch({ w: 900 })).toEqual({ w: 52 });
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(clock(575)).toBe("09:35");
  });

  it("lists the week with what the person can do with their own entries", async () => {
    page("/calendar/");
    expect(await screen.findByRole("heading", { level: 2, name: "7. Dezember – 13. Dezember 2026" })).toBeTruthy();
    expect(screen.getByText("1 Vorschlag wartet auf deine Antwort.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Liste" }).getAttribute("aria-current")).toBe("page");
    expect(screen.getByRole("link", { name: /Woche danach/ }).getAttribute("href")).toBe("/calendar/?view=list&w=1");
    expect(row("Spaziergang").getByText("Routine · wöchentlich")).toBeTruthy();
    expect(row("Spaziergang").queryByRole("button", { name: "Erledigt" })).toBeNull(); // a routine is not ticked off
    expect(
      row("Therapie")
        .getByRole("link", { name: /Kalender-App/ })
        .getAttribute("href"),
    ).toBe(therapy.ics);
    expect(row("Zahnarzt").queryByRole("button")).toBeNull(); // another calendar's: read only
    expect(
      screen.getByRole("link", { name: "Deine Einträge auch bei Synthetic Kalender zeigen" }).getAttribute("href"),
    ).toBe("/sources/synthetic/");
    fireEvent.click(row("Atemübung").getByRole("button", { name: "Annehmen" }));
    fireEvent.click(row("Therapie").getByRole("button", { name: "Erledigt" }));
    fireEvent.click(row("Geburtstag").getByRole("button", { name: "Löschen" }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(sent().map((call) => call.url.split("/").slice(-2).join("/"))).toEqual([
      `${offer.uid}/accept`,
      `${therapy.uid}/done`,
      `${birthday.uid}/delete`,
    ]);
  });

  it("opens an entry in the form with its own day, saves it and goes to its week", async () => {
    const router = page("/calendar/?view=list");
    await screen.findByText("Spaziergang");
    fireEvent.click(row("Spaziergang").getByRole("button", { name: "Ändern" }));
    expect(await screen.findByText("Eintrag ändern")).toBeTruthy();
    expect((screen.getByLabelText("Tag") as HTMLInputElement).value).toBe("2026-11-04"); // the routine's first day
    expect((screen.getByLabelText(/Jede Woche/) as HTMLInputElement).checked).toBe(true);
    fireEvent.change(screen.getByLabelText("Was"), { target: { value: "Langer Spaziergang" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.url).toContain(`/api/v1/calendar/${walk.uid}`);
    expect(sent()[0]?.body).toEqual({
      title: "Langer Spaziergang",
      kind: "routine",
      day: "2026-11-04",
      start: "09:30",
      end: "",
      weekly: true,
      note: "",
    });
    await waitFor(() => expect(router.state.location.search).toEqual({ view: "list", d: "2026-11-04" }));
    expect(fetched().at(-1)).toBe("?d=2026-11-04");
    expect(await screen.findByText("Etwas eintragen")).toBeTruthy(); // the form starts anew
  });

  it("keeps the form when the server refuses", async () => {
    outcome = { saved: false, said: [{ level: "error", text: "Das Ende muss nach dem Beginn liegen.", html: false }] };
    setBoot({ formal: true });
    const router = page("/calendar/?view=list&w=2");
    await screen.findByText("Therapie");
    expect(fetched()[0]).toBe("?w=2");
    fireEvent.change(screen.getByLabelText("Was"), { target: { value: "Synthetic" } });
    fireEvent.click(screen.getByRole("button", { name: "Eintragen", hidden: true }));
    expect(await screen.findByText("Das Ende muss nach dem Beginn liegen.")).toBeTruthy();
    expect((screen.getByLabelText("Was") as HTMLInputElement).value).toBe("Synthetic");
    expect(router.state.location.search).toEqual({ view: "list", w: 2 });
    expect(screen.getByLabelText("Notiz (nur für Sie)")).toBeTruthy();
  });

  it("draws the day as a grid: blocks by their minutes and lanes, the hours stretched to a late entry", async () => {
    page("/calendar/?view=day&d=2026-12-09");
    expect(await screen.findByRole("heading", { level: 2, name: "Mittwoch, 9. Dezember 2026" })).toBeTruthy();
    expect(fetched()[0]).toBe("?d=2026-12-09");
    expect(window.localStorage.getItem("kindly.calendar")).toBe("day"); // remembered: the layout only
    const block = screen.getByRole("link", { name: "Ändern: 09:00–10:00 Therapie" });
    expect(block.style.top).toBe("144px"); // three hours below 06:00, 48px each
    expect(block.style.height).toBe("46px");
    expect(block.style.width).toBe("calc(50% - 3px)");
    const beside = screen.getByRole("link", { name: "Ändern: 09:30 Spaziergang" });
    expect(beside.style.left).toBe("50%");
    expect(beside.className).toContain("is-short");
    expect(
      screen.getByText("Atemübung", { selector: ".cal-event-title" }).closest("div.cal-event")?.className,
    ).toContain("is-suggested");
    expect(screen.getByRole("link", { name: "Geburtstag" }).className).toContain("cal-chip");
    expect(document.querySelectorAll(".cal-hour").length).toBe(16); // 06:00 to 22:00
    expect(document.querySelectorAll(".cal-col").length).toBe(1);
    expect(document.querySelector(".cal-now")).toBeNull(); // not today
    expect(screen.getByRole("link", { name: "Nächster Tag" }).getAttribute("href")).toBe(
      "/calendar/?view=day&d=2026-12-10",
    );
    expect(screen.getByRole("link", { name: "Heute" }).getAttribute("href")).toBe("/calendar/?view=day&d=2026-12-11");
    expect(screen.getByRole("heading", { level: 3, name: "Einträge des Tages" })).toBeTruthy();
  });

  it("starts an entry from a click on a free time, and moves one that is dragged with the mouse", async () => {
    page("/calendar/?view=week");
    await screen.findByRole("link", { name: "Ändern: 09:00–10:00 Therapie" });
    expect(document.querySelectorAll(".cal-hour").length).toBe(18); // stretched to the appointment at 23:00
    expect((document.querySelector(".cal-now") as HTMLElement).style.top).toBe("192px");
    const columns = document.querySelectorAll<HTMLElement>(".cal-col");
    expect(columns.length).toBe(7);
    fireEvent.click(columns[0] as HTMLElement, { clientY: 250 }); // 250px = 5.2 hours below 06:00
    expect((screen.getByLabelText("Tag") as HTMLInputElement).value).toBe("2026-12-07");
    expect((screen.getByLabelText("von") as HTMLInputElement).value).toBe("11:00");
    expect((screen.getByLabelText("bis") as HTMLInputElement).value).toBe("12:00");
    const block = screen.getByRole("link", { name: "Ändern: 09:00–10:00 Therapie" });
    const pointer = (type: string, y: number) =>
      new MouseEvent(type, { bubbles: true, clientX: 0, clientY: y, button: 0 });
    const down = pointer("pointerdown", 150);
    Object.defineProperty(down, "pointerType", { value: "mouse" });
    fireEvent(block, down);
    fireEvent(document, pointer("pointermove", 246)); // two hours down
    expect(screen.getByText("11:00–12:00", { selector: ".cal-event-time" })).toBeTruthy();
    fireEvent(document, pointer("pointerup", 246));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain(`/api/v1/calendar/${therapy.uid}/move`);
    expect(sent()[0]?.body).toEqual({ from_day: "2026-12-09", day: "2026-12-09", start: "11:00" });
    fireEvent.click(block); // the click that ends the drag opens nothing
    expect(screen.queryByText("Eintrag ändern")).toBeNull();
  });
});
