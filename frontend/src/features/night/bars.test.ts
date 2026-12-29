import { describe, expect, it } from "vitest";
import { amount, minutesText, shortDay } from "../../app/format";
import { bar } from "./bars";

describe("the time bar from 18:00 to 12:00", () => {
  it("places an interval by the person's clock, not the browser's", () => {
    // 23:00 to 06:00 in Berlin (winter: UTC+1)
    expect(bar("2026-12-09T22:00:00Z", "2026-12-10T05:00:00Z")).toEqual([300, 420]);
  });
  it("counts a start after midnight from the evening before", () => {
    expect(bar("2026-12-10T00:30:00Z", "2026-12-10T05:00:00Z")).toEqual([450, 270]); // 01:30 Berlin
  });
  it("cuts what lies outside and drops what lies outside entirely", () => {
    expect(bar("2026-12-09T15:00:00Z", "2026-12-09T18:00:00Z")).toEqual([0, 60]); // 16:00 to 19:00
    expect(bar("2026-12-09T12:00:00Z", "2026-12-09T13:00:00Z")).toBeNull(); // a nap at 13:00
  });
});

describe("values as people read them", () => {
  it("writes durations in hours and minutes", () => {
    expect(minutesText(45)).toBe("45 min");
    expect(minutesText(450)).toBe("7 h 30 min");
    expect(minutesText(420)).toBe("7 h");
    expect(amount(7.5, { unit: "h", decimals: 1, duration: 60, clock: null })).toBe("7 h 30 min");
  });
  it("writes a day as weekday and date without a dot after the weekday", () => {
    expect(shortDay("2026-12-10")).toBe("Do 10.12.");
  });
  it("writes numbers with the value's decimals and the German signs", () => {
    expect(amount(3.24, { unit: "/h", decimals: 1, duration: null, clock: null })).toBe("3,2 /h");
    expect(amount(10083, { unit: "", decimals: 0, duration: null, clock: null })).toBe("10.083");
    expect(amount(6.5, { unit: "h", decimals: 1, duration: null, clock: "h" })).toBe("6:30");
  });
});
