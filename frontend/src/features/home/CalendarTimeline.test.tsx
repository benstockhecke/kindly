import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { BodyOf } from "./api";
import { CalendarTimeline } from "./CalendarTimeline";

const item = (time: string, end: string, title: string, color = "outlook_write:Arbeit") => ({
  time,
  end,
  title,
  place: "",
  source: "Outlook Kalender · Arbeit",
  color,
  suggested: false,
  past: false,
});

const body: BodyOf<"calendar"> = {
  kind: "calendar",
  view: "timeline",
  calendars: [],
  colours: {},
  href: "/plan/",
  days: [
    {
      day: "2026-12-20",
      items: [
        item("", "", "Urlaub"),
        item("09:00", "10:30", "Lernen"),
        item("09:30", "10:00", "Anruf", "own"),
        item("19:00", "20:30", "Yoga"),
        item("05:00", "05:30", "Früh"),
      ],
    },
  ],
};

describe("the calendar as hours", () => {
  it("draws blocks at their time, side by side when they overlap, all-day ones above", () => {
    const { container } = render(<CalendarTimeline body={body} />);
    const block = (title: string) => screen.getByText(title).closest(".cal-block") as HTMLElement;
    expect(screen.getByText("Urlaub").className).toContain("cal-allday");
    // the axis starts at 5 because of the early appointment: 09:00 is 4 hours down
    expect(block("Lernen").style.top).toBe(`${4 * 34}px`);
    expect(block("Lernen").style.width).toBe("50%");
    expect(block("Anruf").style.left).toBe("50%");
    expect(block("Anruf").className).toContain("cal-own");
    expect(block("Yoga").className).toBe(block("Lernen").className); // the same calendar, the same colour
    expect(container.querySelectorAll(".cal-hours span")[0]?.textContent).toBe("05");
  });

  it("paints a calendar in the colour the person chose (request, 2026-12-18", () => {
    render(<CalendarTimeline body={{ ...body, colours: { "outlook_write:Arbeit": "c6", own: "c1" } }} />);
    const block = (title: string) => screen.getByText(title).closest(".cal-block") as HTMLElement;
    expect(block("Lernen").className).toContain("cal-c6");
    expect(block("Anruf").className).toContain("cal-c1");
  });
});
