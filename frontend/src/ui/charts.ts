// The site's chart library (static/js/chartkit.js, boardcharts.js), called by the app: the shell loads it for
// pages that draw charts (core/spa.py: shell(charts=True)). It stays the one code that draws the analyses'
// charts until it is ported in a step of its own (ADR-0162, addendum 2026-12-12). It draws into an element the app
// hands it; React never touches what is inside.
type Draw = (holder: HTMLElement, chart: unknown, periods: unknown[], options?: Record<string, unknown>) => void;

interface Library {
  draw: Draw; // any chart by its kind
  line: Draw;
  scatter: Draw;
  pattern: Draw;
  table: Draw;
  describe(holder: HTMLElement, chart: unknown, periods: unknown[], withTable: boolean): void; // in words, for readers
  csv(config: unknown, chart: unknown, periods: unknown[], title: string): void; // hands the chart's numbers as a file
}

/** How a value reads: unit, decimals, a time of day or a duration (chartkit.js: amount). */
export interface ValueMeta {
  unit?: string;
  decimals: number;
  clock?: string;
  duration?: number;
}

interface Kit {
  DAY: number;
  today(): number; // today at midnight, UTC, in milliseconds
  number(value: number, decimals: number): string;
  amount(value: number, meta: ValueMeta, decimals?: number, signed?: boolean): string;
  unitAfter(meta: ValueMeta): string;
  i18n(): Record<string, string | undefined>; // the library's own texts, from the shell
}

export function chartLibrary(): Library | null {
  return (window as unknown as { kindlyBoardCharts?: Library }).kindlyBoardCharts ?? null;
}

export function chartKit(): Kit | null {
  return (window as unknown as { kindlyChart?: Kit }).kindlyChart ?? null;
}
