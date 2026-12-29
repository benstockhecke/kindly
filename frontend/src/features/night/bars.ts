// Where an interval lies on the list's time bar from 18:00 to 12:00 the next day (DR-08), in minutes, in the
// person's time zone.
import { minuteOfDay } from "../../app/format";

export const BAR_MINUTES = 18 * 60;
export const BAR_MIDNIGHT = 6 * 60;
const clamp = (minutes: number) => Math.max(0, Math.min(BAR_MINUTES, minutes));

/** [start, length] on the bar, or null when the interval lies outside it. */
export function bar(start: string, end: string): [number, number] | null {
  const minute = minuteOfDay(start);
  // before noon the night began the evening before: 01:30 lies 7.5 hours after 18:00
  const from = minute < 12 * 60 ? minute + 6 * 60 : minute - 18 * 60;
  const length = Math.floor((new Date(end).getTime() - new Date(start).getTime()) / 60000);
  const a = clamp(from);
  const b = clamp(from + length);
  return b > a ? [a, b - a] : null;
}
