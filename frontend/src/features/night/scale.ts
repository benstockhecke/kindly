// The geometry of the night's rows: a scale with clean ticks and lines in a box of 1000 x 100 units. Pure
// functions, no React: tested in scale.test.ts.

export interface Scale {
  low: number;
  high: number;
  ticks: number[];
}

/** A scale with ticks at 1, 2, 2.5 or 5 times a power of ten, three or four of them. */
export function niceScale(low: number, high: number, fromZero = false): Scale {
  let from = fromZero ? Math.min(0, low) : low;
  let to = high;
  if (to <= from) to = from + 1;
  const raw = (to - from) / 3;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw - 1e-12) ?? 10 * power;
  from = Math.floor(from / step + 1e-9) * step;
  to = Math.ceil(to / step - 1e-9) * step;
  const ticks: number[] = [];
  for (let value = from; value <= to + step / 1000; value += step) ticks.push(Number(value.toFixed(6)));
  return { low: from, high: to, ticks };
}

export const BOX = { width: 1000, height: 100, top: 4, bottom: 4 };

/** Where a moment (seconds) lies on the axis, in the box's units. */
export function xOf(seconds: number, start: number, end: number): number {
  return ((seconds - start) / (end - start)) * BOX.width;
}

/** Where a value lies in the row, in the box's units (the top is the highest value). */
export function yOf(value: number, scale: Scale): number {
  const usable = BOX.height - BOX.top - BOX.bottom;
  return BOX.height - BOX.bottom - ((value - scale.low) / (scale.high - scale.low)) * usable;
}

/** The points as polylines, broken where two points lie further apart than ``gap`` seconds. A point on its own
 * becomes a short dash, so it is not lost. */
export function linePaths(
  points: readonly (readonly [number, number])[],
  start: number,
  end: number,
  scale: Scale,
  gap: number,
): string[] {
  const lines: [number, number][][] = [];
  let current: [number, number][] = [];
  let last: number | null = null;
  for (const [seconds, value] of points) {
    if (seconds < start || seconds > end) continue;
    if (last !== null && seconds - last > gap && current.length) {
      lines.push(current);
      current = [];
    }
    current.push([xOf(seconds, start, end), yOf(value, scale)]);
    last = seconds;
  }
  if (current.length) lines.push(current);
  return lines.map((line) => {
    const first = line[0] as [number, number];
    const drawn = line.length === 1 ? [first, [first[0] + 4, first[1]] as [number, number]] : line;
    return drawn.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  });
}

/** The point of a series nearest to a moment, if it lies within ``reach`` seconds. */
export function nearest(
  points: readonly (readonly [number, number])[],
  seconds: number,
  reach: number,
): readonly [number, number] | null {
  let best: readonly [number, number] | null = null;
  let distance = Number.POSITIVE_INFINITY;
  for (const point of points) {
    const d = Math.abs(point[0] - seconds);
    if (d < distance) {
      distance = d;
      best = point;
    }
  }
  return best && distance <= reach ? best : null;
}

/** The middle value of a list (for the table's hours). */
export function median(values: readonly number[]): number | null {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2
    ? (sorted[middle] as number)
    : ((sorted[middle - 1] as number) + (sorted[middle] as number)) / 2;
}
