import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ValueHistory } from "./api";
import { ValuePage } from "./ValuePage";

const value: ValueHistory = {
  code: "loinc:93832-4",
  name: "Schlafdauer",
  about: "Wie lange du laut Uhr geschlafen hast.",
  unit: "",
  summary: {
    count: 2,
    first: "2026-12-09",
    last: "2026-12-10",
    low: "6 h 40 min",
    high: "7 h",
    recent: { n: 3, mean: "6 h 50 min", low: "6 h 40 min", high: "7 h" },
  },
  chart: {
    code: "loinc:93832-4",
    unit: "h",
    decimals: 1,
    duration: 60,
    clock: null,
    sparse: false,
    series: [["2026-12-09", 7]],
    reference: null,
    scale: null,
  },
  rows: [
    {
      day: "2026-12-10",
      value: "6 h 40 min",
      mark: { label: "Garmin", icon: null, logo: "/static/sources/logos/garmin.svg", ai: false },
      others: [{ label: "Apple Health", value: "6 h 55 min" }],
    },
    {
      day: "2026-12-09",
      value: "7 h",
      mark: { label: "Eigener Eintrag", icon: "pencil", logo: null, ai: false },
      others: [],
    },
  ],
  back: "/values/",
};

const drawn = vi.fn();
let served: unknown = value;
let status = 200;

function show(code = "loinc:93832-4") {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <ValuePage code={code} />
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  drawn.mockClear();
  served = value;
  status = 200;
  (window as unknown as { kindlyValueChart: unknown }).kindlyValueChart = drawn;
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () => new Response(JSON.stringify(served), { status, headers: { "Content-Type": "application/json" } }),
    ),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  delete (window as unknown as { kindlyValueChart?: unknown }).kindlyValueChart;
});

describe("the page of one value", () => {
  it("says what the value is and sums it up in numbers as people read them", async () => {
    show();
    expect(await screen.findByRole("heading", { level: 1, name: "Schlafdauer" })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).getAttribute("title")).toBe("loinc:93832-4");
    expect(document.body.textContent).not.toContain("loinc:"); // the catalogue code only as a tooltip (DR-09)
    expect(screen.getByText("Wie lange du laut Uhr geschlafen hast.")).toBeTruthy();
    expect(
      screen.getByText("2 Tage mit Wert, vom 09.12.2026 bis 10.12.2026; zwischen 6 h 40 min und 7 h."),
    ).toBeTruthy();
    expect(screen.getByText("Letzte 14 Tage (3 Werte): im Mittel 6 h 50 min, von 6 h 40 min bis 7 h.")).toBeTruthy();
    expect(document.title).toBe("Schlafdauer · kindly");
  });

  it("hands the chart's data to the site's script, with the markup it draws into", async () => {
    show();
    await screen.findByRole("heading", { level: 1, name: "Schlafdauer" });
    expect(drawn).toHaveBeenCalledTimes(1);
    expect(drawn.mock.calls[0]?.[0]).toEqual(value.chart);
    expect(document.querySelector("[data-chart]")?.getAttribute("data-label")).toBe("Schlafdauer");
    expect([...document.querySelectorAll("[data-range]")].map((b) => b.getAttribute("data-range"))).toEqual([
      "30",
      "90",
      "365",
      "0",
    ]);
    expect(document.querySelector("[data-chart-controls]")).toBeTruthy();
    expect(screen.getByText("7-Tage-Mittel", { exact: false })).toBeTruthy();
  });

  it("lists every day with its source and what other sources say", async () => {
    show();
    await screen.findByRole("heading", { level: 1, name: "Schlafdauer" });
    const rows = [...document.querySelectorAll(".value-table tbody tr")].map((row) =>
      [...row.children].map((c) => c.textContent?.trim()),
    );
    expect(rows[0]).toEqual(["10.12.2026", "6 h 40 min", "Garmin", "Apple Health: 6 h 55 min"]);
    expect(rows[1]).toEqual(["09.12.2026", "7 h", "Eigener Eintrag", "–"]);
  });

  it("a laboratory value: one day, its unit, single points and the laboratory's range in the legend", async () => {
    served = {
      ...value,
      name: "HbA1c",
      unit: "%",
      about: "",
      summary: { count: 1, first: "2026-12-01", last: "2026-12-01", low: "5,6", high: "5,6", recent: null },
      chart: { ...value.chart, sparse: true, reference: [null, 5.7] },
    };
    show("loinc:4548-4");
    expect(
      await screen.findByText("1 Tag mit Wert, vom 01.12.2026 bis 01.12.2026; zwischen 5,6 und 5,6. Einheit: %."),
    ).toBeTruthy();
    expect(screen.getByText("Messwert", { exact: false })).toBeTruthy();
    expect(screen.getByText("Referenzbereich des Labors", { exact: false })).toBeTruthy();
  });

  it("says so when the value could not be loaded", async () => {
    status = 500;
    show();
    expect((await screen.findByRole("alert")).textContent).toContain("konnte nicht geladen werden");
    expect(drawn).not.toHaveBeenCalled();
  });
});
