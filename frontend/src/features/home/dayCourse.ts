// Where today's values of a slider lie in the small chart: pure geometry from the raw values (0 to 100).
import { minuteOfDay } from "../../app/format";

export const WIDTH = 300;
export const HEIGHT = 64;
const PAD = 6;

export interface Dot {
  x: number;
  y: number;
}

/** The hours shown: at least 7 to 22 o'clock, wider when an entry lies outside. */
export function span(minutes: readonly number[]): [number, number] {
  const first = Math.min(7 * 60, ...minutes.map((m) => Math.floor(m / 60) * 60));
  const last = Math.max(22 * 60, ...minutes.map((m) => Math.ceil(m / 60) * 60));
  return [first, last === first ? first + 60 : last];
}

export function dots(rated: readonly { at: string; value: number }[]): { dots: Dot[]; hours: [number, number] } {
  const minutes = rated.map((r) => minuteOfDay(r.at));
  const [first, last] = span(minutes);
  const x = (m: number) => PAD + ((m - first) / (last - first)) * (WIDTH - 2 * PAD);
  const y = (v: number) => PAD + (1 - Math.min(100, Math.max(0, v)) / 100) * (HEIGHT - 2 * PAD);
  return {
    dots: rated.map((r, n) => ({ x: x(minutes[n] ?? first), y: y(r.value) })),
    hours: [first / 60, last / 60],
  };
}
