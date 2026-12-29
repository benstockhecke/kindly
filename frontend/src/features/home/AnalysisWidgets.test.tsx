import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import { AnalysisWidget, ChartMissing, ChartWidget, ConnectionsWidget, NormalRangeWidget } from "./AnalysisWidgets";

const draw = vi.fn((holder: HTMLElement) => {
  holder.appendChild(document.createElement("svg"));
});
beforeEach(() => {
  draw.mockClear();
  (window as unknown as { kindlyBoardCharts: unknown }).kindlyBoardCharts = { draw };
});
afterEach(() => {
  delete (window as unknown as { kindlyBoardCharts?: unknown }).kindlyBoardCharts;
});

describe("charts on the start page", () => {
  const chart = { type: "line", values: [{ name: "Ruhepuls" }] };
  const periods = [{ label: "90 Tage" }];

  it("hands the chart to the site's chart library, with the box's size", () => {
    render(
      <ChartWidget
        body={{ kind: "chart", chart, periods, foot: { label: "Mein Tab", href: "/analysis/boards/3/" } }}
      />,
    );
    expect(draw).toHaveBeenCalledTimes(1);
    const [holder, drawn, drawnPeriods, options] = draw.mock.calls[0] as unknown as [
      HTMLElement,
      unknown,
      unknown,
      unknown,
    ];
    expect(holder.className).toBe("w-chart");
    expect(drawn).toBe(chart);
    expect(drawnPeriods).toBe(periods);
    expect(options).toEqual({ height: 80, noTable: true }); // jsdom has no layout: the lowest height
    expect(holder.querySelector("svg")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Mein Tab" }).getAttribute("href")).toBe("/analysis/boards/3/");
  });

  it("stays empty without the library instead of failing", () => {
    delete (window as unknown as { kindlyBoardCharts?: unknown }).kindlyBoardCharts;
    render(<ChartWidget body={{ kind: "chart", chart, periods, foot: null }} />);
    expect(document.querySelector(".w-chart")?.childElementCount).toBe(0);
  });

  it("says what a chart still needs", () => {
    setBoot({ formal: true });
    render(<ChartMissing body={{ kind: "chart_missing", why: "two" }} />);
    render(<ChartMissing body={{ kind: "chart_missing", why: "choose" }} />);
    render(<ChartMissing body={{ kind: "chart_missing", why: "board" }} />);
    expect(screen.getByText(/X gegen Y braucht zwei Werte/)).toBeTruthy();
    expect(screen.getByText("Wählen Sie in den Einstellungen Werte aus.")).toBeTruthy();
    expect(screen.getByText(/aus einem Ihrer Analyse-Tabs/)).toBeTruthy();
  });

  it("the normal range: the server's sentence, the band chart, or why there is none", () => {
    const band = { type: "band", band: [] };
    render(
      <NormalRangeWidget
        body={{
          kind: "hrv",
          name: "HRV",
          text: "unter deinem üblichen Bereich",
          attention: true,
          together: null,
          chart: band,
          href: "/analysis/run/4/",
          updating: false,
        }}
      />,
    );
    expect(screen.getByText(/unter deinem üblichen Bereich/).className).toBe("w-text w-text--attention");
    expect(screen.getByRole("figure", { name: "HRV: 7-Tage-Mittel und üblicher Bereich" })).toBeTruthy();
    expect((draw.mock.calls[0] as unknown[])[1]).toBe(band);
    const none = {
      kind: "hrv" as const,
      name: null,
      text: "",
      attention: false,
      together: null,
      chart: null,
      href: null,
    };
    render(<NormalRangeWidget body={{ ...none, updating: true }} />);
    expect(screen.getByText(/berechnet gerade deinen üblichen Bereich/)).toBeTruthy();
    render(<NormalRangeWidget body={{ ...none, updating: false }} />);
    expect(screen.getByText(/noch keinen üblichen Bereich/)).toBeTruthy();
  });
});

describe("what the analyses found, in the server's words", () => {
  it("connections: each sentence with its strength", () => {
    const row = 'Wenn <strong>Ruhepuls</strong> höher war … <span class="strength strength-2">mittel</span>';
    render(<ConnectionsWidget body={{ kind: "connections", rows: [row], updating: false, href: "/analysis/" }} />);
    expect(document.querySelector(".w-list li strong")?.textContent).toBe("Ruhepuls");
    expect(document.querySelector(".w-list .strength-2")?.textContent).toBe("mittel");
    expect(screen.getByRole("link", { name: "Alle Zusammenhänge" })).toBeTruthy();
    render(<ConnectionsWidget body={{ kind: "connections", rows: [], updating: false, href: "/analysis/" }} />);
    expect(screen.getByText("Noch kein Zusammenhang, der einen genaueren Blick lohnt.")).toBeTruthy();
  });

  it("an own analysis: its name and day, findings, cards or a sentence", () => {
    render(
      <AnalysisWidget
        body={{
          kind: "analysis",
          heading: "Trends · 10.12.2026 · läuft",
          findings: ['<li><details class="finding"><summary>Ein Befund</summary></details></li>'],
          cards: [{ name: "Schritte", text: "steigen seit drei Wochen" }],
          text: "Ein Satz.",
          href: "/analysis/run/9/",
        }}
      />,
    );
    expect(screen.getByText("Trends").tagName).toBe("STRONG");
    expect(screen.getByText(/10\.12\.2026 · läuft/)).toBeTruthy();
    expect(document.querySelector("ul.w-findings details.finding summary")?.textContent).toBe("Ein Befund");
    expect(screen.getByText(/steigen seit drei Wochen/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ganze Analyse" }).getAttribute("href")).toBe("/analysis/run/9/");
    render(
      <AnalysisWidget body={{ kind: "analysis", heading: null, findings: [], cards: [], text: null, href: null }} />,
    );
    expect(screen.getByText(/Wähle in den Einstellungen eine selbst gestartete Analyse/)).toBeTruthy();
  });
});
