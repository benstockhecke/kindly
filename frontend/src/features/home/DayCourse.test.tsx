import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { BodyOf } from "./api";
import { DayCourse } from "./DayCourse";
import { dots, span } from "./dayCourse";

const body = (course: "none" | "table" | "chart", today: { at: string; value: number }[]): BodyOf<"checkin"> => ({
  kind: "checkin",
  scales: [
    {
      key: "tension.level",
      text: "Wie angespannt bist du gerade?",
      low: "entspannt",
      high: "unerträglich angespannt",
      examples: {},
    },
  ],
  diary: "/mind/diary/",
  course,
  today,
  note: false,
});
// a time in Berlin, wherever the tests run
const at = (h: number, m = 0) => new Date(Date.UTC(2026, 11, 21, h - 1, m)).toISOString();

describe("today's course below a slider (request, 2026-12-21", () => {
  it("shows nothing unless chosen", () => {
    const { container } = render(<DayCourse body={body("none", [{ at: at(9), value: 40 }])} />);
    expect(container.textContent).toBe("");
  });

  it("says so when nothing was entered today", () => {
    render(<DayCourse body={body("chart", [])} />);
    expect(screen.getByText("Heute noch nichts eingetragen.")).toBeTruthy();
  });

  it("lists the entries of the day as a table", () => {
    render(
      <DayCourse
        body={body("table", [
          { at: at(8, 15), value: 40 },
          { at: at(13, 5), value: 75 },
        ])}
      />,
    );
    const rows = within(screen.getByRole("table")).getAllByRole("row");
    expect(rows.map((r) => r.textContent)).toEqual(["UhrzeitWert", "08:1540", "13:0575"]);
  });

  it("draws them as a small chart, named for screen readers", () => {
    const { container } = render(
      <DayCourse
        body={body("chart", [
          { at: at(8), value: 0 },
          { at: at(20), value: 100 },
        ])}
      />,
    );
    expect(screen.getByRole("img").getAttribute("aria-label")).toBe("Verlauf heute: 08:00 0, 20:00 100");
    expect(container.querySelectorAll("circle").length).toBe(2);
    expect(container.querySelector("polyline")).toBeTruthy();
    // the ends of the scale above and below, the hours alone in their row (request, 2026-12-21, tablet)
    expect(screen.getByText("↑ unerträglich angespannt")).toBeTruthy();
    expect(screen.getByText("↓ entspannt")).toBeTruthy();
    expect(container.querySelector("figcaption")?.textContent).toBe("7:0022:00");
  });

  it("spans at least 7 to 22 o'clock, wider for an entry outside; high values lie higher", () => {
    expect(span([9 * 60])).toEqual([7 * 60, 22 * 60]);
    expect(span([5 * 60 + 30, 23 * 60 + 10])).toEqual([5 * 60, 24 * 60]);
    const drawn = dots([
      { at: at(8), value: 10 },
      { at: at(9), value: 90 },
    ]);
    expect(drawn.hours).toEqual([7, 22]);
    expect((drawn.dots[1]?.y ?? 0) < (drawn.dots[0]?.y ?? 0)).toBe(true);
    expect((drawn.dots[1]?.x ?? 0) > (drawn.dots[0]?.x ?? 0)).toBe(true);
  });
});
