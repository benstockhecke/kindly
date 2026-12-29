import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import {
  PatternsWidget,
  SharesWidget,
  SleepRegularityWidget,
  SourcesWidget,
  TrendsWidget,
  WeekReviewWidget,
} from "./TextWidgets";
import { TodayWidget } from "./TodayWidget";

function show(widget: ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{widget}</QueryClientProvider>);
}

describe("today", () => {
  afterEach(() => vi.unstubAllGlobals());
  const body = {
    kind: "today" as const,
    lines: [
      {
        time: "08:00",
        title: "Blutdruck messen",
        href: "/reminders/",
        status: null,
        later: false,
        done: { uid: "3f0c", day: "2026-12-11", time: "08:00" },
      },
      { time: "20:00", title: "Tagebuch", href: "/reminders/", status: null, later: true, done: null },
      { time: "14:30", title: "Physiotherapie", href: null, status: "suggested" as const, later: false, done: null },
    ],
    daily: [{ label: "Tagebuch schreiben", href: "/mind/diary/" }],
    calendar: "/plan/?view=day",
    diary: "/mind/diary/",
    plan: "/plan/tasks/",
  };

  it("lists the day, marks what is not due yet and what is only suggested", () => {
    show(<TodayWidget body={body} />);
    expect(screen.getByRole("link", { name: "Blutdruck messen" }).getAttribute("href")).toBe("/reminders/");
    expect(screen.getByText("20:00").closest("li")?.className).toBe("muted");
    expect(screen.getByText("Physiotherapie").textContent).toBe("Physiotherapie (vorgeschlagen)");
    expect(screen.getAllByRole("button").length).toBe(1); // only the due reminder can be ticked
    expect(screen.getByRole("link", { name: "Kalender" }).getAttribute("href")).toBe("/plan/?view=day");
    expect(screen.getByRole("link", { name: "Tagebuch schreiben" })).toBeTruthy();
  });

  it("marks a due reminder done over the API, with the CSRF value", async () => {
    const calls: { url: string; body: unknown; csrf: string | null }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        calls.push({
          url: request.url,
          body: request.method === "POST" ? await request.clone().json() : null,
          csrf: request.headers.get("X-CSRFToken"),
        });
        return new Response(JSON.stringify({ done: true }), { headers: { "Content-Type": "application/json" } });
      }),
    );
    show(<TodayWidget body={body} />);
    fireEvent.click(screen.getByRole("button", { name: "fertig: Blutdruck messen" }));
    await waitFor(() => expect(calls.length).toBeGreaterThan(0));
    expect(calls[0]?.url).toContain("/api/v1/reminders/done");
    expect(calls[0]?.body).toEqual({ uid: "3f0c", day: "2026-12-11", time: "08:00", state: "done" });
    expect(calls[0]?.csrf).toBe("test-csrf");
  });

  it("says so when nothing is planned, and when a tick was not saved", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("{}", { status: 404, headers: { "Content-Type": "application/json" } })),
    );
    show(<TodayWidget body={{ ...body, lines: [] }} />);
    expect(screen.getByText("Für heute ist nichts geplant.")).toBeTruthy();
    show(<TodayWidget body={body} />);
    fireEvent.click(screen.getByRole("button", { name: "fertig: Blutdruck messen" }));
    expect((await screen.findByRole("alert")).textContent).toContain("nicht gespeichert");
  });
});

describe("the widgets of sentences", () => {
  it("patterns: the cards, or what is happening instead", () => {
    const card = { name: "Ruhepuls", text: "montags höher", href: "/analysis/explore/?pattern=a", also: ["HRV"] };
    show(<PatternsWidget body={{ kind: "patterns", cards: [card], updating: false, href: "/analysis/explore/" }} />);
    expect(screen.getByText("Beschrieben, nicht erklärt.")).toBeTruthy();
    expect(screen.getByText(/HRV genauso/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Alle Muster" })).toBeTruthy();
    show(<PatternsWidget body={{ kind: "patterns", cards: [], updating: true, href: "/a/" }} />);
    expect(screen.getByText("kindly sucht gerade nach Mustern. Das dauert etwa eine Minute.")).toBeTruthy();
  });

  it("trends: the server's sentence with its small drawing", () => {
    const card = { name: "Schritte", text: "seit drei Wochen mehr", href: "/t/1", path: "M0,0L1,1", line: "M0,1L1,1" };
    show(<TrendsWidget body={{ kind: "trends", cards: [card], mine: false, updating: false, href: "/t/" }} />);
    const drawing = screen.getByRole("img", { name: "Schritte: seit drei Wochen mehr" });
    expect(drawing.querySelector("path.mini-line")?.getAttribute("d")).toBe("M0,0L1,1");
    setBoot({ formal: true });
    show(<TrendsWidget body={{ kind: "trends", cards: [], mine: true, updating: false, href: "/t/" }} />);
    expect(screen.getByText(/Sie beobachten noch keinen Trend/)).toBeTruthy();
  });

  it("sleep regularity: the months as meters", () => {
    const months = [{ month: "Nov.", sri: "82", width: 82 }];
    show(
      <SleepRegularityWidget
        body={{ kind: "sleep_regularity", text: "Index 82 von 100.", months, href: "/r/1/", updating: false }}
      />,
    );
    expect((document.querySelector("meter") as HTMLMeterElement).value).toBe(82);
    show(
      <SleepRegularityWidget
        body={{ kind: "sleep_regularity", text: null, months: [], href: null, updating: false }}
      />,
    );
    expect(screen.getByText("Noch keine aufgezeichneten Nächte.")).toBeTruthy();
  });

  it("the weekly review: one thing to watch, then what went well", () => {
    show(
      <WeekReviewWidget
        body={{
          kind: "week_review",
          first: "2026-12-04",
          last: "2026-12-10",
          watch: ["Weniger Schlaf"],
          good: ["Mehr Schritte"],
        }}
      />,
    );
    expect(screen.getByText(/4\. Dez – 10\. Dez · gegenüber der Woche davor/)).toBeTruthy();
    expect(screen.getByText("Weniger Schlaf").closest("ul")?.className).toContain("w-review--watch");
    show(
      <WeekReviewWidget body={{ kind: "week_review", first: "2026-12-04", last: "2026-12-10", watch: [], good: [] }} />,
    );
    expect(screen.getByText(/braucht kindly in beiden Wochen/)).toBeTruthy();
  });

  it("shares: who may see what, and that nothing is sold", () => {
    const mine = [{ label: "Dr. Beispiel", domains: "Schlaf, Blutdruck", looked: "3 Tagen", until: "2027-01-31" }];
    show(
      <SharesWidget
        body={{ kind: "shares", mine, to_me: [{ email: "kind@example.com", href: "/care/1/" }], href: "/s/" }}
      />,
    );
    expect(screen.getByText("zuletzt vor 3 Tagen angesehen · bis 31.01.2027")).toBeTruthy();
    expect(screen.getByRole("link", { name: "kind@example.com" })).toBeTruthy();
    expect(screen.queryByText(/Wir verkaufen keine Daten/)).toBeNull(); // no reassurance that unsettles (request, 2026-12-12
    show(<SharesWidget body={{ kind: "shares", mine: [], to_me: [], href: "/s/" }} />);
    expect(screen.getByText("Niemand: Du teilst nichts.")).toBeTruthy();
  });

  it("data sources: what is actually there", () => {
    const rows = [
      { label: "Garmin", status: "verbunden", ok: true, measured: "2026-12-10", has_data: true, imported: "2 Stunden" },
      { label: "Polar", status: "getrennt", ok: false, measured: null, has_data: false, imported: null },
      { label: "Hevy", status: "verbunden", ok: true, measured: null, has_data: false, imported: null },
    ];
    show(<SourcesWidget body={{ kind: "sources", rows, href: "/sources/" }} />);
    expect(screen.getByText("neueste Werte vom 10.12.2026 · letzter Import vor 2 Stunden")).toBeTruthy();
    expect(screen.getByText("noch keine Daten")).toBeTruthy();
    expect(screen.getByText("wartet auf die ersten Daten")).toBeTruthy();
    expect(document.querySelectorAll(".w-dot--ok").length).toBe(2);
  });
});
