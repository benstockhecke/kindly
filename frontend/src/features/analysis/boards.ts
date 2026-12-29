// The shapes of the workspace: a tab's settings as the server stores them (analysis/boards.py: clean) and what its
// charts show (compute). All computing happens on the server; the app only edits the settings and lets the site's
// chart library draw.
import type { components } from "../../api/schema";

export type Choices = components["schemas"]["ChartChoices"];
export type Named = components["schemas"]["NamedPeriodOut"];

export interface Value {
  f: string; // the value's code
  t: string; // how it is taken: "none", "avg" (with ``w`` days), ...
  w?: number;
}
export interface Period {
  preset?: string;
  start?: string;
  end?: string;
  name?: string;
}
export interface ChartSettings {
  id: string;
  type: string;
  title?: string;
  values: Value[];
  x?: Value;
  lag?: number;
  mark?: string;
  scale?: string;
  group?: string;
  res?: string;
  ma?: number[];
  trend?: boolean;
  curve?: boolean;
  filter?: string;
  width?: number;
  sums?: boolean;
}
export interface Settings {
  periods: Period[];
  charts: ChartSettings[];
}
/** One chart as computed: read by the chart library; the app looks only at these few fields. */
export interface Shown {
  type: string;
  filter?: string;
  when?: string;
  x?: { name: string };
  y?: { name: string };
  value?: { label: string };
  values?: { name: string }[];
}
export interface Computed {
  periods: { label: string; start: string; end: string }[];
  charts: Record<string, Shown | undefined>;
}

export const DAY = 86_400_000;
export const iso = (time: number) => new Date(time).toISOString().slice(0, 10);
export const toTime = (day: string) => Date.parse(`${day}T00:00:00Z`);

/** Today at midnight, UTC, in milliseconds: the days of the charts are counted in UTC. */
export function today(): number {
  const now = new Date();
  return Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
}

/** The title of a chart that has none of its own: its values by name. */
export function autoTitle(chart: ChartSettings, choices: Choices): string {
  const name = (value: Value | undefined) =>
    choices.values.find((known) => known.code === value?.f)?.name ?? value?.f ?? "";
  if (chart.type === "scatter") return `${name(chart.values[0])} ↔ ${name(chart.x)}`;
  return chart.values.map(name).join(" · ");
}

/** The next free id of a chart on a tab: "c" and a number. */
export function nextId(charts: ChartSettings[]): string {
  return `c${Math.max(0, ...charts.map((chart) => Number(chart.id.slice(1)) || 0)) + 1}`;
}
