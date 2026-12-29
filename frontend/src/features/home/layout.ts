// The grid rule of the start page (ADR-0024): widgets never overlap; since 2026-12-13 they stay where they were put,
// gaps included (Ben: "freier verteilen, sodass ich bewusst Lücken lassen kann"). What is shown is as tall as its
// content (fitted).
export interface Placed {
  id: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

export const ROW = 76; // --row-height of .home-grid
export const GAP = 12;
export const NARROW = "(max-width: 50rem)"; // one column: rows grow with their content by themselves

const overlaps = (a: Placed, b: Placed) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/** The widgets without overlaps: ``first`` keeps its place, the others move down as far as needed. Nothing floats
 * up, so the person can leave gaps on purpose (request, 2026-12-13. */
export function resolve<T extends Placed>(widgets: readonly T[], first?: string): T[] {
  const order = widgets
    .map((w) => ({ ...w }))
    .sort((a, b) => {
      if ((a.id === first) !== (b.id === first)) return a.id === first ? -1 : 1;
      return a.y - b.y || a.x - b.x;
    });
  const placed: T[] = [];
  for (const w of order) {
    while (placed.some((o) => overlaps(w, o))) w.y += 1;
    placed.push(w);
  }
  return placed; // nothing floats up: a gap the person leaves stays (request, 2026-12-13
}

// What is shown (request, 2026-12-12: never smaller than the content, and the arranged height only as far as it gives
// similar widgets the same height: up to the next whole arranged row above the content and one row more. A chart has
// no height of its own: it is as tall as arranged. Heights are in fine rows of FINE pixels; a widget is followed by
// GAP pixels.
export const FINE = 8;
export const PER_ROW = (ROW + GAP) / FINE; // fine rows in one arranged row

/** The fine rows of a widget ``pixels`` high, the gap below included. */
export function fineRows(pixels: number): number {
  return Math.ceil((pixels + GAP) / FINE);
}

/** The pixels of ``rows`` arranged rows. */
export function rowPixels(rows: number): number {
  return rows * ROW + (rows - 1) * GAP;
}

/** The whole arranged rows a widget with ``content`` pixels of content is shown in, arranged ``rows`` high: never
 * fewer than the content needs, at most one more (request, 2026-12-12: the grid of before, "aber alles was ich heute
 * gesagt habe": same rows, same height; never smaller than the content; no large empty area). */
export function shownRows(content: number, rows: number): number {
  const needs = neededRows(content);
  return Math.max(needs, Math.min(rows, needs + 1));
}

/** The whole arranged rows ``content`` pixels of content need. */
export function neededRows(content: number): number {
  return Math.max(1, Math.ceil((content + GAP) / (ROW + GAP)));
}

/** The layout as shown: each widget in whole arranged rows (``shownRows``; a widget missing in ``natural``, a chart,
 * as arranged), without overlaps; gaps the person left stay. Widgets with the same rows are equally tall, on the same grid.
 * In fine rows for the stylesheet (PER_ROW to an arranged row). The order of ``base`` is kept. */
export function fitted<T extends Placed>(base: readonly T[], natural: Readonly<Record<string, number>>): T[] {
  const heights: Record<string, number> = {};
  for (const w of base) {
    const pixels = natural[w.id];
    heights[w.id] = (pixels === undefined ? w.h : shownRows(pixels, w.h)) * PER_ROW;
  }
  return flowed(base, heights, PER_ROW);
}

/** The layout with new heights, fluid (request, 2026-12-18: "eine Lücke … durch den verringerten Inhalt … fluider"):
 * each widget keeps the distance to what lies above it in its columns as arranged, so a gap the person left stays,
 * and the room a widget no longer needs closes; one that grew pushes those below down. ``heights`` and the result
 * in units of ``scale`` arranged rows (1: arranged rows; PER_ROW: fine rows); a widget missing in ``heights`` keeps
 * its arranged height. The order of ``base`` is kept. */
export function flowed<T extends Placed>(
  base: readonly T[],
  heights: Readonly<Record<string, number>>,
  scale = 1,
): T[] {
  const order = [...base].sort((a, b) => a.y - b.y || a.x - b.x);
  const done: { from: T; to: T }[] = [];
  for (const w of order) {
    const above = done.filter((d) => d.from.x < w.x + w.w && w.x < d.from.x + d.from.w && d.from.y + d.from.h <= w.y);
    let y = w.y * scale;
    if (above.length > 0) {
      const arranged = Math.max(...above.map((d) => d.from.y + d.from.h));
      const shown = Math.max(...above.map((d) => d.to.y + d.to.h));
      y = shown + (w.y - arranged) * scale;
    }
    done.push({ from: w, to: { ...w, y, h: heights[w.id] ?? w.h * scale } });
  }
  return inOrder(base, resolve(done.map((d) => d.to)));
}

// --- Arranging (edit mode) ---------------------------------------------------------------------------------

export const COLUMNS = 12;
export type Size = { min: readonly [number, number]; max: readonly [number, number] };
export type Step = "up" | "down" | "left" | "right" | "wider" | "narrower" | "taller" | "shorter";
export const STEPS: readonly Step[] = ["up", "down", "left", "right", "wider", "narrower", "taller", "shorter"];
const clamp = (value: number, low: number, high: number) => Math.max(low, Math.min(high, value));

/** One press of an arrow or size button (keyboards, and wherever dragging is hard; WCAG 2.5.7). */
export function stepped<T extends Placed>(layout: readonly T[], id: string, how: Step, size: Size): T[] {
  const next = layout.map((w) => ({ ...w }));
  const w = next.find((o) => o.id === id);
  if (!w) return next;
  if (how === "up") w.y = Math.max(0, w.y - 1);
  else if (how === "down")
    w.y += 1; // one row; what is in the way moves down (2026-12-13: free places, no floating up)
  else if (how === "left") w.x = Math.max(0, w.x - 1);
  else if (how === "right") w.x = Math.min(COLUMNS - w.w, w.x + 1);
  else if (how === "wider") w.w = Math.min(size.max[0], COLUMNS - w.x, w.w + 1);
  else if (how === "narrower") w.w = Math.max(size.min[0], w.w - 1);
  else if (how === "taller") w.h = Math.min(size.max[1], w.h + 1);
  else w.h = Math.max(size.min[1], w.h - 1);
  return inOrder(layout, resolve(next, id));
}

/** The layout while a widget is dragged by (dx, dy) cells from where the drag began. */
export function dragged<T extends Placed>(
  start: readonly T[],
  id: string,
  mode: "move" | "resize",
  dx: number,
  dy: number,
  size: Size,
): T[] {
  const next = start.map((w) => ({ ...w }));
  const w = next.find((o) => o.id === id);
  if (!w) return next;
  if (mode === "move") {
    w.x = clamp(w.x + dx, 0, COLUMNS - w.w);
    w.y = Math.max(0, w.y + dy);
  } else {
    w.w = clamp(w.w + dx, size.min[0], Math.min(size.max[0], COLUMNS - w.x));
    w.h = clamp(w.h + dy, size.min[1], size.max[1]);
  }
  return inOrder(start, resolve(next, id));
}

/** The rows a widget is stored with while arranging, ``content`` pixels of content, arranged ``rows`` high: as shown
 * (``shownRows``), or after a change of width what the content needs; always within its kind's sizes. Outside those,
 * the server would store another height than measured, and the widgets below were pushed down again and again (Ben,
 * 2026-12-18: "bewegten sich einige Widgets von alleine nach unten"). */
export function storedRows(content: number, rows: number, size: Size, widened: boolean): number {
  const wanted = widened ? neededRows(content) : shownRows(content, rows);
  return clamp(wanted, size.min[1], size.max[1]);
}

/** Every widget moved up as far as there is room, in its order (request, 2026-12-18: closing the gaps at once). */
export function compacted<T extends Placed>(layout: readonly T[]): T[] {
  const placed: T[] = [];
  for (const w of [...layout].sort((a, b) => a.y - b.y || a.x - b.x)) {
    const up = { ...w };
    while (up.y > 0 && !placed.some((o) => overlaps({ ...up, y: up.y - 1 }, o))) up.y -= 1;
    placed.push(up);
  }
  return inOrder(layout, placed);
}

/** Without one widget; the others stay where they are. */
export function without<T extends Placed>(layout: readonly T[], id: string): T[] {
  const rest = layout.filter((w) => w.id !== id);
  return inOrder(rest, resolve(rest));
}

export function sameLayout(a: readonly Placed[], b: readonly Placed[]): boolean {
  const places = (layout: readonly Placed[]) =>
    layout
      .map((w) => `${w.id}:${w.x},${w.y},${w.w},${w.h}`)
      .sort()
      .join("|");
  return places(a) === places(b);
}

function inOrder<T extends Placed>(order: readonly T[], placed: readonly T[]): T[] {
  const byId = new Map(placed.map((w) => [w.id, w]));
  return order.map((w) => byId.get(w.id) as T);
}
