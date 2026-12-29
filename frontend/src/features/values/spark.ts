// The small chart on a value's tile: the days of the chosen period, the person's median as a line across, and
// what stands under the number when the server gave no rating. Pure functions; the tile only draws.
import type { TileChart } from "./api";

const DAY = 86400000;
export const WIDTH = 200;
export const HEIGHT = 44;
const PAD = 5;

export interface Point {
  t: number;
  v: number;
}

export interface Drawing {
  points: Point[];
  median: number;
  medianY: number;
  path: string | null;
  dots: { x: number; y: number; r: number }[];
  end: { x: number; y: number };
  x: (t: number) => number;
  nearest: (px: number) => Point;
}

export type Remark =
  | { kind: "none" } // no values in the period
  | { kind: "events"; on: number; of: number } // on 3 of 14 days
  | { kind: "higher" | "lower" | "usual" } // own ratings: words, not signs (ADR-0060)
  | { kind: "days"; count: number } // too few days to say more
  | { kind: "nothing" };

export function median(values: readonly number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? (sorted[middle] as number)
    : ((sorted[middle - 1] as number) + (sorted[middle] as number)) / 2;
}

function rolling(points: readonly Point[], days: number): Point[] {
  const found: Point[] = [];
  for (const p of points) {
    const window = points.filter((q) => q.t <= p.t && q.t > p.t - days * DAY);
    if (window.length >= Math.ceil(days / 2))
      found.push({ t: p.t, v: window.reduce((s, q) => s + q.v, 0) / window.length });
  }
  return found;
}

/** The values of the last ``period`` days up to ``today`` (00:00 UTC of the person's day). */
export function inPeriod(chart: TileChart, period: number, today: number): Point[] {
  return chart.series
    .map(([day, v]) => ({ t: Date.parse(`${day}T00:00:00Z`), v }))
    .filter((p) => p.t > today - period * DAY);
}

export function draw(chart: TileChart, points: Point[], period: number, today: number): Drawing | null {
  const first = points[0];
  const last = points[points.length - 1];
  if (!first || !last) return null;
  const values = points.map((p) => p.v);
  let low = Math.min(...values);
  let high = Math.max(...values);
  if (low === high) {
    low -= 1;
    high += 1;
  }
  // a series shorter than the period starts at its own first value, not as a scribble at the right edge (DR-15)
  const from = Math.max(today - period * DAY, first.t - DAY);
  const span = Math.max(today - from, 2 * DAY);
  const x = (t: number) => PAD + ((t - from) / span) * (WIDTH - 2 * PAD);
  const y = (v: number) => HEIGHT - PAD - ((v - low) / (high - low)) * (HEIGHT - 2 * PAD);
  const mid = median(values);
  // over longer periods the trend matters, not each day: the 7-day average
  const drawn = period > 30 && !chart.sparse && points.length >= 14 ? rolling(points, 7) : points;
  let path: string | null = null;
  let dots: Drawing["dots"] = [];
  if (chart.events) {
    dots = points.filter((p) => p.v > 0).map((p) => ({ x: x(p.t), y: y(p.v), r: 3 }));
  } else {
    if (drawn.length >= 5)
      path = drawn
        .map((p, i) => {
          const before = drawn[i - 1];
          const jump = !before || (p.t - before.t) / DAY > 7;
          return `${jump ? "M" : "L"}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`;
        })
        .join("");
    if (points.length <= 12 || drawn.length < 5) dots = points.map((p) => ({ x: x(p.t), y: y(p.v), r: 2.5 }));
  }
  return {
    points,
    median: mid,
    medianY: y(mid),
    path,
    dots,
    end: { x: x(last.t), y: y(last.v) },
    x,
    nearest: (px) => {
      const t = from + ((px - PAD) / (WIDTH - 2 * PAD)) * span;
      return points.reduce((best, p) => (Math.abs(p.t - t) < Math.abs(best.t - t) ? p : best), first);
    },
  };
}

/** What stands under the number when the server gave no rating (the server's rating always comes first). */
export function remark(chart: TileChart, points: readonly Point[]): Remark {
  if (points.length === 0) return { kind: "none" };
  const values = points.map((p) => p.v);
  if (chart.events) return { kind: "events", on: points.filter((p) => p.v > 0).length, of: points.length };
  if (chart.soft && points.length >= 5) {
    const mid = median(values);
    const spread = Math.sqrt(values.reduce((s, v) => s + (v - mid) ** 2, 0) / values.length) || 1;
    const d = (points[points.length - 1] as Point).v - mid;
    return { kind: Math.abs(d) < spread / 2 ? "usual" : d > 0 ? "higher" : "lower" };
  }
  if (points.length < 5) return { kind: "days", count: points.length };
  return { kind: "nothing" };
}
