import { describe, expect, it } from "vitest";
import { compacted, dragged, flowed, ROW, rowPixels, sameLayout, stepped, storedRows, without } from "./layout";

const size = { min: [3, 2] as const, max: [6, 4] as const };

describe("arranging without creeping (request, 2026-12-18: widgets moved down by themselves)", () => {
  it("stores rows only within the kind's sizes", () => {
    expect(storedRows(rowPixels(7), 4, size, false)).toBe(4); // more than the kind allows: its largest
    expect(storedRows(ROW / 2, 4, size, true)).toBe(2); // less than it allows: its smallest
    expect(storedRows(rowPixels(3), 4, size, false)).toBe(4); // the one row more stays
  });

  it("leaves a layout as it is once the stored rows are those measured", () => {
    const layout = [
      { id: "a", x: 0, y: 0, w: 6, h: 4 },
      { id: "b", x: 0, y: 5, w: 6, h: 2 },
    ];
    const rows = { a: storedRows(rowPixels(7), 4, size, false), b: 2 };
    let now = layout;
    for (let round = 0; round < 5; round += 1) now = flowed(now, rows);
    expect(now).toEqual(layout); // the same each round: nothing creeps down
  });

  it("closes every gap at once when asked", () => {
    const layout = [
      { id: "a", x: 0, y: 3, w: 6, h: 2 },
      { id: "b", x: 6, y: 9, w: 6, h: 2 },
      { id: "c", x: 0, y: 12, w: 12, h: 2 },
    ];
    expect(compacted(layout).map((w) => [w.id, w.y])).toEqual([
      ["a", 0],
      ["b", 0],
      ["c", 2],
    ]);
  });
});

describe("the rules of arranging", () => {
  // the widgets of the start page in Arrange.test.tsx
  const base = [
    { id: "w1", x: 0, y: 0, w: 6, h: 2 },
    { id: "w2", x: 6, y: 0, w: 6, h: 3 },
    { id: "w3", x: 0, y: 2, w: 6, h: 3 },
  ];
  const size = { min: [3, 2], max: [6, 8] } as const;
  it("steps stay on the grid and within the kind's sizes", () => {
    expect(stepped(base, "w1", "left", size)[0]).toMatchObject({ x: 0 });
    expect(stepped(base, "w2", "right", size)[1]).toMatchObject({ x: 6 }); // 6 wide at column 7: no further
    expect(stepped(base, "w1", "narrower", size)[0]).toMatchObject({ w: 5 });
    expect(stepped(base, "w1", "taller", size)[2]).toMatchObject({ y: 3 }); // the one below moves down
    expect(sameLayout(stepped(base, "w1", "up", size), base)).toBe(true);
  });
  it("dragging starts from where the drag began each time and never overlaps", () => {
    const moved = dragged(base, "w1", "move", 6, 0, size);
    expect(moved[0]).toMatchObject({ x: 6, y: 0 });
    expect(moved[1]).toMatchObject({ x: 6, y: 2 }); // the chart that was there moves below it
    expect(dragged(base, "w1", "resize", 9, 9, size)[0]).toMatchObject({ w: 6, h: 8 });
    expect(dragged(base, "w1", "resize", -9, -9, size)[0]).toMatchObject({ w: 3, h: 2 });
    expect(base[0]).toMatchObject({ x: 0, y: 0, w: 6, h: 2 });
  });
  it("without a widget the others stay: a gap stays a gap", () => {
    expect(without(base, "w1").map((w) => [w.id, w.y])).toEqual([
      ["w2", 0],
      ["w3", 2],
    ]);
  });
});
