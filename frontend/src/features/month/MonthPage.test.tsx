import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Month } from "./api";
import { MonthPage } from "./MonthPage";

const sleep = { name: "Schlaf", full: "Schlafdauer", value: "7:00", unit: "h" };
const pulse = { name: "Ruhepuls", full: "Ruhepuls (Uhr)", value: "57", unit: "/min" };
const dayOf = (day: string, more: Partial<Month["weeks"][number]["days"][number]> = {}) => ({
  day,
  inside: true,
  today: false,
  future: false,
  values: [],
  ...more,
});
const november: Month = {
  first: "2026-11-01",
  previous: "2026-10-01",
  following: "2026-12-01",
  this_month: false,
  weekdays: ["2026-10-26", "2026-10-27", "2026-10-28", "2026-10-29", "2026-10-30", "2026-10-31", "2026-11-01"],
  weeks: [
    {
      number: 44,
      cover: 2,
      days: [
        dayOf("2026-10-26", { inside: false }),
        dayOf("2026-10-27", { inside: false }),
        dayOf("2026-10-28", { inside: false }),
        dayOf("2026-10-29", { inside: false }),
        dayOf("2026-10-30", { inside: false }),
        dayOf("2026-10-31", { inside: false, values: [sleep] }),
        dayOf("2026-11-01", { values: [sleep, pulse] }),
      ],
      average: [
        { ...sleep, count: 2 },
        { ...pulse, count: 2 },
      ],
    },
  ],
  shown: true,
  missing: ["Schritte"],
  available: [
    { code: "loinc:93832-4", name: "Schlafdauer", checked: true },
    { code: "loinc:40443-4", name: "Ruhepuls", checked: true },
    { code: "loinc:41950-7", name: "Schritte", checked: false },
  ],
  max_values: 6,
  back: "/values/",
};

const calls: { method: string; url: string; body: unknown }[] = [];
let answer: (url: string) => Month = () => november;

function show(search = "") {
  window.history.replaceState(null, "", `/values/month/${search}`);
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <MonthPage />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  calls.length = 0;
  answer = () => november;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const body = request.method === "PUT" ? await request.clone().json() : null;
      calls.push({ method: request.method, url: request.url, body });
      const found = request.method === "PUT" ? body : answer(request.url);
      return new Response(JSON.stringify(found), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the month calendar", () => {
  it("shows the month a link asks for, each value named in its cell, the week's average on the right", async () => {
    show("?m=2026-11");
    expect(await screen.findByRole("heading", { level: 1, name: "November 2026" })).toBeTruthy();
    expect(calls[0]?.url).toContain("/api/v1/health/month/2026-11");
    expect(screen.getByRole("columnheader", { name: "Montag" })).toBeTruthy();
    const cells = [...document.querySelectorAll("tbody td")];
    expect(cells[5]?.className).toBe("month-day month-day--outside");
    expect(cells[5]?.querySelector(".month-date")?.textContent).toBe("31. Okt");
    expect(cells[0]?.textContent).toBe("26. Oktkeine Werte");
    expect(cells[6]?.querySelector(".month-date")?.textContent).toBe("1.");
    expect(cells[6]?.querySelector("dl")?.textContent).toBe("Schlaf7:00 hRuhepuls57 /min");
    expect(cells[6]?.querySelector("dl div")?.getAttribute("title")).toBe("Schlafdauer");
    expect(cells[7]?.querySelector(".month-date")?.textContent).toBe("Woche 44 · 2 Tage"); // said once for the week
    expect(cells[7]?.querySelector("dl")?.textContent).toBe("Schlaf7:00 hRuhepuls57 /min");
    expect(screen.getByText("Keine Werte in diesem Monat: Schritte")).toBeTruthy();
    expect(document.title).toBe("November 2026 · Meine Werte · kindly");
  });

  it("says per value how many days an average rests on when they differ", async () => {
    const week = november.weeks[0] as Month["weeks"][number];
    answer = () => ({
      ...november,
      weeks: [
        {
          ...week,
          cover: null,
          average: [
            { ...sleep, count: 2 },
            { ...pulse, count: 1 },
          ],
        },
      ],
    });
    show("?m=2026-11");
    await screen.findByRole("heading", { level: 1, name: "November 2026" });
    const weekCell = document.querySelector("td.month-week");
    expect(weekCell?.querySelector(".month-date")?.textContent).toBe("Woche 44");
    expect(weekCell?.querySelector("dl")?.textContent).toBe("Schlaf7:00 h2 TageRuhepuls57 /min1 Tag");
  });

  it("changes the month without loading a page", async () => {
    answer = (url) =>
      url.includes("2026-10")
        ? { ...november, first: "2026-10-01", previous: "2026-09-01", following: "2026-11-01" }
        : november;
    show("?m=2026-11");
    fireEvent.click(await screen.findByRole("button", { name: "← Oktober 2026" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Oktober 2026" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Dieser Monat" }));
    await waitFor(() => expect(calls.some((call) => call.url.endsWith("/month/now"))).toBe(true));
    expect(window.location.search).toBe("?m=2026-11"); // the address stays
  });

  it("stores which values are shown in the account and asks for the month again", async () => {
    setBoot({ formal: true });
    show("?m=2026-11");
    expect(await screen.findByText(/Bis zu 6 Werte\. kindly merkt sich Ihre Auswahl/)).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Schritte"));
    fireEvent.click(screen.getByLabelText("Ruhepuls"));
    fireEvent.click(screen.getByRole("button", { name: "Ansehen", hidden: true }));
    await waitFor(() => expect(calls.some((call) => call.method === "PUT")).toBe(true));
    const put = calls.find((call) => call.method === "PUT");
    expect(put?.url).toContain("/api/v1/health/month-values");
    expect(put?.body).toEqual({ codes: ["loinc:93832-4", "loinc:41950-7"] });
    await waitFor(() => expect(calls.filter((call) => call.method === "GET").length).toBe(2));
  });

  it("says so when the month has no values", async () => {
    answer = () => ({ ...november, shown: false, missing: [], weeks: [], available: [] });
    show();
    expect((await screen.findAllByText("Keine Werte in diesem Monat.")).length).toBeGreaterThan(0);
    expect(document.querySelector("table.month")).toBeNull();
  });
});
