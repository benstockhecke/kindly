// What the server hands the app before its first call (core/spa.py: boot): how to address the person, their time
// zone, the CSRF value and the frame of pages this shell belongs to.
export interface Boot {
  language: string;
  formal: boolean;
  /** hints to crisis lines (KINDLY_CRISIS_HINTS): off until switched on (request, 2026-12-12 */
  crisis_hints?: boolean;
  time_zone: string;
  csrf: string;
  frame: string;
  /** The address of the icons' sprite (its name carries the release). */
  icons: string;
  brand: string;
  version: string;
  /** Offline use (ADR-0163): this account may set it up; the tag of the account (not its id); this is the shell
   * the service worker shows without a network. */
  offline_use: boolean;
  account: string;
  offline: boolean;
}

const FALLBACK: Boot = {
  language: "de",
  formal: false,
  time_zone: "Europe/Berlin",
  csrf: "",
  frame: "",
  icons: "/static/icons/sprite.svg",
  brand: "kindly",
  version: "dev",
  offline_use: false,
  account: "",
  offline: false,
};

/** The device's own zone where the shell names none (the offline shell). */
function zone(value: string | undefined): string {
  return value || Intl.DateTimeFormat().resolvedOptions().timeZone || FALLBACK.time_zone;
}

let current: Boot | null = null;

export function boot(): Boot {
  if (current === null) {
    const holder = typeof document === "undefined" ? null : document.getElementById("app-boot");
    const given = holder?.textContent ? (JSON.parse(holder.textContent) as Partial<Boot>) : {};
    current = { ...FALLBACK, ...given, time_zone: zone(given.time_zone) };
  }
  return current;
}

/** Offline, once unlocked: the person's own zone from the sealed copy (app/offline/copy.ts). */
export function setZone(zone: string): void {
  try {
    new Intl.DateTimeFormat("en", { timeZone: zone });
  } catch {
    return; // not a zone this browser knows: the device's stays
  }
  current = { ...boot(), time_zone: zone };
}

/** For tests: another person, language or zone. */
export function setBoot(values: Partial<Boot>): void {
  current = { ...FALLBACK, ...values };
}
