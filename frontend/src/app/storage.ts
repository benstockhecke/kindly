// The only place of the app that may touch the browser's storage (tests/rules.test.ts). Health data never go in
// here: they stay in memory (ADR-0162, section 2). What is kept: that a hint was closed and how the person likes to
// look at charts, nothing about a person's values. The names are the ones the pages used, so a hint closed there stays closed here.
const NEWS = "kindly-news-closed";

/** "Where to find what" was closed: a cookie, so that the server leaves it out from the first paint on. */
export function closeIntro(): void {
  // biome-ignore lint/suspicious/noDocumentCookie: the Cookie Store API is not in every browser kindly supports
  document.cookie = "kindly_nav_intro=1; path=/; max-age=31536000; SameSite=Lax; Secure";
}

/** The version whose "What's new" the person closed, or null. */
export function newsClosed(): string | null {
  try {
    return window.localStorage.getItem(NEWS);
  } catch {
    return null; // private mode
  }
}

export function closeNews(version: string): void {
  try {
    window.localStorage.setItem(NEWS, version);
  } catch {
    // private mode: closed until the page is loaded again
  }
}

const PERIOD = "kindly.period"; // the period of the small charts on "My values": a preference, no value

/** The period the person last chose for the small charts, in days. */
export function chartPeriod(fallback: number): number {
  try {
    const stored = Number(window.localStorage.getItem(PERIOD));
    return stored > 0 ? stored : fallback;
  } catch {
    return fallback;
  }
}

export function keepChartPeriod(days: number): void {
  try {
    window.localStorage.setItem(PERIOD, String(days));
  } catch {
    // private mode: the choice holds until the page is loaded again
  }
}

const CALENDAR = "kindly.calendar"; // how the calendar is laid out (list, week, day): a preference, no entry

/** The layout of the calendar the person last chose. */
export function calendarView(): string {
  try {
    return window.localStorage.getItem(CALENDAR) ?? "";
  } catch {
    return "";
  }
}

export function keepCalendarView(view: string): void {
  try {
    window.localStorage.setItem(CALENDAR, view);
  } catch {
    // private mode: the choice holds until the page is loaded again
  }
}

const EXPLORE = "kindly.explore"; // how the person last explored: which values are ticked, the view, the window; no value itself

/** The last exploration as it was kept (JSON), or "". */
export function exploreView(): string {
  try {
    return window.localStorage.getItem(EXPLORE) ?? "";
  } catch {
    return "";
  }
}

export function keepExploreView(view: string): void {
  try {
    window.localStorage.setItem(EXPLORE, view);
  } catch {
    // private mode: the choices hold until the page is loaded again
  }
}

/** Send with Enter: kept in this browser, shared with the chat window (src/static/js/assistant.js). */
const ENTER_KEY = "kindly-assistant-enter-sends";

export function readEnterSends(): boolean {
  try {
    return localStorage.getItem(ENTER_KEY) === "1";
  } catch {
    return false; // private mode: off
  }
}

export function keepEnterSends(on: boolean): void {
  try {
    localStorage.setItem(ENTER_KEY, on ? "1" : "0");
  } catch {
    // not kept
  }
}
