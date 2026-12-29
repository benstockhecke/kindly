// The geometry of a value widget's small curve (request, 2026-12-11: calm, a trend beside the number; no axis in the
// card). Pure functions: the component only draws what they give.
const DAY = 86400000;
export const HEIGHT = 44; // as .spark-svg in the stylesheet
const MARGIN = { left: 4, right: 6, top: 6, bottom: 6 };
const ROLL_FROM = 40; // more points than this: a 7-day mean instead of every day
const LINE_FROM = 5; // fewer points: dots, a line would claim a course that is not there (DR-15)
const GAP_DAYS = 7;

export interface Point {
  t: number; // milliseconds, the day at 00:00 UTC
  v: number;
}

export interface Drawing {
  width: number;
  points: Point[];
  path: string | null;
  dots: { x: number; y: number }[];
  band: { y: number; height: number } | null;
  left: number;
  inner: number;
  x: (t: number) => number;
  y: (v: number) => number;
  nearest: (px: number) => Point;
}

export function toPoints(series: readonly (readonly [string, number])[]): Point[] {
  return series.map(([day, v]) => ({ t: Date.parse(`${day}T00:00:00Z`), v }));
}

/** The mean of the last ``days`` days at each point; points with too few days before them fall away. */
export function rolling(points: readonly Point[], days: number): Point[] {
  const found: Point[] = [];
  for (const p of points) {
    const window = points.filter((q) => q.t <= p.t && q.t > p.t - days * DAY);
    if (window.length >= Math.ceil(days / 2))
      found.push({ t: p.t, v: window.reduce((sum, q) => sum + q.v, 0) / window.length });
  }
  return found;
}

export function draw(points: Point[], band: readonly [number, number] | null, width: number): Drawing | null {
  const first = points[0];
  const last = points[points.length - 1];
  if (!first || !last) return null;
  const values = points.map((p) => p.v).concat(band ? [band[0], band[1]] : []);
  let low = Math.min(...values);
  let high = Math.max(...values);
  if (low === high) {
    low -= 1;
    high += 1;
  }
  let start = first.t;
  let end = last.t;
  if (start === end) {
    start -= DAY;
    end += DAY;
  }
  const inner = width - MARGIN.left - MARGIN.right;
  const x = (t: number) => MARGIN.left + ((t - start) / (end - start)) * inner;
  const y = (v: number) => HEIGHT - MARGIN.bottom - ((v - low) / (high - low)) * (HEIGHT - MARGIN.top - MARGIN.bottom);
  const drawn = points.length > ROLL_FROM ? rolling(points, 7) : points;
  let path: string | null = null;
  if (drawn.length >= LINE_FROM) {
    path = drawn
      .map((p, i) => {
        const before = drawn[i - 1];
        const jump = !before || (p.t - before.t) / DAY > GAP_DAYS;
        return `${jump ? "M" : "L"}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`;
      })
      .join("");
  }
  let shownBand: Drawing["band"] = null;
  if (band) {
    const top = y(Math.min(high, band[1]));
    const bottom = y(Math.max(low, band[0]));
    if (bottom > top) shownBand = { y: top, height: bottom - top };
  }
  return {
    width,
    points,
    path,
    dots: path ? [] : points.map((p) => ({ x: x(p.t), y: y(p.v) })),
    band: shownBand,
    left: MARGIN.left,
    inner,
    x,
    y,
    nearest: (px) => {
      const t = start + ((px - MARGIN.left) / inner) * (end - start);
      return points.reduce((best, p) => (Math.abs(p.t - t) < Math.abs(best.t - t) ? p : best), first);
    },
  };
}
