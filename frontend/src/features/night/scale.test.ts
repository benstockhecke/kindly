import { describe, expect, it } from "vitest";
import { linePaths, median, nearest, niceScale, xOf, yOf } from "./scale";

describe("niceScale", () => {
  it("has clean ticks and starts at zero where asked", () => {
    expect(niceScale(3.2, 17.9, true)).toEqual({ low: 0, high: 20, ticks: [0, 10, 20] });
    expect(niceScale(88, 97)).toEqual({ low: 85, high: 100, ticks: [85, 90, 95, 100] });
  });
  it("survives a flat series", () => {
    expect(niceScale(5, 5).ticks.length).toBeGreaterThan(1);
  });
});

describe("lines", () => {
  const scale = { low: 0, high: 10, ticks: [0, 5, 10] };
  it("places time and value in the box", () => {
    expect(xOf(1800, 0, 3600)).toBe(500);
    expect(yOf(10, scale)).toBe(4);
    expect(yOf(0, scale)).toBe(96);
  });
  it("breaks a line at a gap and keeps a single point as a dash", () => {
    const paths = linePaths(
      [
        [0, 0],
        [60, 10],
        [1000, 5],
      ],
      0,
      3600,
      scale,
      300,
    );
    expect(paths).toHaveLength(2);
    expect(paths[1]?.split(" ")).toHaveLength(2);
  });
  it("leaves out what lies outside the night", () => {
    expect(
      linePaths(
        [
          [-10, 1],
          [5000, 2],
        ],
        0,
        3600,
        scale,
        300,
      ),
    ).toEqual([]);
  });
});

describe("reading values", () => {
  it("finds the nearest point within reach only", () => {
    const points = [
      [100, 1],
      [200, 2],
    ] as const;
    expect(nearest(points, 190, 150)).toEqual([200, 2]);
    expect(nearest(points, 900, 150)).toBeNull();
  });
  it("takes the middle value", () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([1, 2, 3, 4])).toBe(2.5);
    expect(median([])).toBeNull();
  });
});
