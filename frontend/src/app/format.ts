// Numbers, dates and times in the person's language and time zone. The API gives raw values (ADR-0162, section 3);
// everything shown goes through here, so a number never appears with the wrong decimal sign.
import { boot } from "./boot";

function locale(): string {
  return boot().language === "en" ? "en-GB" : "de-DE";
}

export function number(value: number, digits = 1): string {
  return new Intl.NumberFormat(locale(), { maximumFractionDigits: digits }).format(value);
}

/** "07:31" in the person's zone. */
export function clock(moment: Date | number | string): string {
  return new Intl.DateTimeFormat(locale(), { hour: "2-digit", minute: "2-digit", timeZone: boot().time_zone }).format(
    toDate(moment),
  );
}

/** "Donnerstag, 10. Dezember 2026" */
export function longDay(day: string): string {
  return new Intl.DateTimeFormat(locale(), {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${day}T00:00:00Z`));
}

/** "Mi 9.12." */
export function shortDay(day: string): string {
  return new Intl.DateTimeFormat(locale(), { weekday: "short", day: "numeric", month: "numeric", timeZone: "UTC" })
    .format(new Date(`${day}T00:00:00Z`))
    .replace(/^(\p{L}+)\.?,?/u, "$1"); // "Mi., 9.12." -> "Mi 9.12."
}

/** 428 -> "7:08" (hours and minutes of a duration). */
/** A moment as day and time ("12.12.2026, 09:30"), from milliseconds. */
export function dateTime(ms: number): string {
  return new Intl.DateTimeFormat(locale(), {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: boot().time_zone,
  }).format(new Date(ms));
}

export function hours(minutes: number): string {
  const total = Math.round(minutes);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
}

/** The day before or after, as "2026-12-09". */
export function shiftDay(day: string, by: number): string {
  const moved = new Date(`${day}T00:00:00Z`);
  moved.setUTCDate(moved.getUTCDate() + by);
  return moved.toISOString().slice(0, 10);
}

/** Today in the person's zone, as "2026-12-11". */
export function today(): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone: boot().time_zone }).format(new Date());
}

function toDate(moment: Date | number | string): Date {
  return moment instanceof Date ? moment : new Date(typeof moment === "number" ? moment * 1000 : moment);
}

/** "09.12.2026" */
export function numericDay(day: string): string {
  return new Intl.DateTimeFormat(locale(), {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(`${day}T00:00:00Z`));
}

/** The minute of the day in the person's zone: 07:31 -> 451. */
export function minuteOfDay(moment: Date | number | string): number {
  const parts = new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: boot().time_zone,
  }).formatToParts(toDate(moment));
  const part = (type: string) => Number(parts.find((p) => p.type === type)?.value ?? 0);
  return part("hour") * 60 + part("minute");
}

/** A number with exactly ``digits`` decimals and thousands separators: 10083 -> "10.083". */
export function fixed(value: number, digits: number): string {
  return new Intl.NumberFormat(locale(), { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(
    value,
  );
}

/** 45 -> "45 min", 450 -> "7 h 30 min", 420 -> "7 h" (as the server's units.minutes_text). */
export function minutesText(minutes: number, digits = 0): string {
  const lead = minutes < 0 ? "−" : "";
  const size = Math.abs(minutes);
  if (Math.round(size) < 60) return `${lead}${fixed(size, digits)} min`;
  const whole = Math.round(size);
  const rest = whole % 60;
  return `${lead}${Math.floor(whole / 60)} h${rest ? ` ${rest} min` : ""}`;
}

/** How a value is written: what the API says about it (the contract's ``Quantity``). */
export interface Written {
  unit: string;
  decimals: number;
  duration: number | null;
  clock: "h" | null;
}

/** The value with its unit as people read it: durations in hours and minutes, times of day as a clock time. */
export function amount(value: number, how: Written): string {
  if (how.clock) {
    const total = ((Math.round(value * 60) % 1440) + 1440) % 1440;
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
  }
  if (how.duration) {
    const minutes = value * how.duration;
    return minutesText(minutes, Math.abs(minutes) < 10 && how.decimals ? 1 : 0);
  }
  return `${fixed(value, how.decimals)} ${how.unit}`.trim();
}

/** "5. Dez" (as the pages wrote it: the month's abbreviation without its dot) */
export function dayAndMonth(day: string): string {
  return new Intl.DateTimeFormat(locale(), { day: "numeric", month: "short", timeZone: "UTC" })
    .format(new Date(`${day}T00:00:00Z`))
    .replace(/\.$/, "");
}

/** "Donnerstag, 10. Dezember" */
export function weekdayAndDay(day: string): string {
  return new Intl.DateTimeFormat(locale(), { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" }).format(
    new Date(`${day}T00:00:00Z`),
  );
}

/** "10. Dezember, 07:31" in the person's zone. */
export function dayAndTime(moment: string): string {
  const zone = boot().time_zone;
  const date = new Intl.DateTimeFormat(locale(), { day: "numeric", month: "long", timeZone: zone }).format(
    new Date(moment),
  );
  return `${date}, ${clock(moment)}`;
}

/** "10.12.2026 07:31" in the person's zone. */
export function dayAndClock(moment: string): string {
  const day = new Intl.DateTimeFormat(locale(), {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    timeZone: boot().time_zone,
  }).format(new Date(moment));
  return `${day} ${clock(moment)}`;
}

/** "10. Dezember" */
export function dayAndMonthLong(day: string): string {
  return new Intl.DateTimeFormat(locale(), { day: "numeric", month: "long", timeZone: "UTC" }).format(
    new Date(`${day}T00:00:00Z`),
  );
}

/** ["Do", "10"]: the short weekday and the day of the month, for the head of a column. */
export function weekdayAndNumber(day: string): [string, string] {
  const date = new Date(`${day}T00:00:00Z`);
  const weekday = new Intl.DateTimeFormat(locale(), { weekday: "short", timeZone: "UTC" }).format(date);
  return [weekday.replace(/\.$/, ""), String(date.getUTCDate())];
}

/** "Dezember 2026" */
export function monthAndYear(day: string): string {
  return new Intl.DateTimeFormat(locale(), { month: "long", year: "numeric", timeZone: "UTC" }).format(
    new Date(`${day}T00:00:00Z`),
  );
}

/** "Montag" */
export function weekdayName(day: string): string {
  return new Intl.DateTimeFormat(locale(), { weekday: "long", timeZone: "UTC" }).format(new Date(`${day}T00:00:00Z`));
}

/** "Dez": the month's abbreviation without its dot. */
export function monthShort(day: string): string {
  return new Intl.DateTimeFormat(locale(), { month: "short", timeZone: "UTC" })
    .format(new Date(`${day}T00:00:00Z`))
    .replace(/\.$/, "");
}
