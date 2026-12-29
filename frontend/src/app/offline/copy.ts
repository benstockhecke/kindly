// The sealed copy of answers the app shows offline (ADR-0163): medications, values, analyses, the diary, the start
// page. While online every answer of these queries is sealed to the device's public key, no unlocking needed;
// offline, once unlocked, they are opened back into the query cache and the pages show them as usual.
import type { Query, QueryClient, QueryKey } from "@tanstack/react-query";
import { boot, setZone } from "../boot";
import { open, seal } from "./crypto";
import { store } from "./store";
import { meta, privateKey } from "./vault";

const MAX_BYTES = 2_000_000; // one answer; anything larger is not kept
const KEPT_DAYS = 90;
const DAY = 86_400_000;

/** The queries whose answers are kept: the pages that work offline. */
const KEPT: readonly (readonly string[])[] = [
  ["meds", "list"],
  ["health", "values"],
  ["health", "value"],
  ["health", "own"],
  ["health", "soreness"],
  ["analysis", "overview"],
  ["analysis", "run"],
  ["analysis", "advice"],
  ["analysis", "energy"],
  ["diary"],
  ["illness"],
  ["home", "start"],
];

export function kept(key: QueryKey): boolean {
  return KEPT.some((prefix) => prefix.every((part, n) => key[n] === part));
}

interface Copy {
  key: QueryKey;
  data: unknown;
  at: number;
}

const name = (key: QueryKey) => JSON.stringify(key);
const aad = (account: string, key: string) => `copy|${account}|${key}`;

/** Seals one answer; quietly does nothing without a set-up device or when it is too large. */
export async function keep(key: QueryKey, data: unknown, at = Date.now()): Promise<void> {
  const found = await meta();
  if (!found || !kept(key)) return;
  const record: Copy = { key, data, at };
  if (JSON.stringify(record).length > MAX_BYTES) return;
  await store().copy.put(name(key), await seal(found.publicKey, record, aad(found.account, name(key))));
}

const ZONE = "zone"; // the person's time zone (a setting of the account), sealed like the rest

/** Keeps the person's time zone, so that times offline read as online. */
export async function keepZone(zone = boot().time_zone): Promise<void> {
  const found = await meta();
  if (!found) return;
  await store().copy.put(ZONE, await seal(found.publicKey, { zone }, aad(found.account, ZONE)));
}

/** Keeps every successful answer of the kept queries from now on. Returns the function that stops it. */
export function follow(client: QueryClient): () => void {
  return client.getQueryCache().subscribe((event) => {
    const query = event.query as Query;
    if (event.type === "updated" && event.action.type === "success" && kept(query.queryKey)) {
      void keep(query.queryKey, query.state.data, query.state.dataUpdatedAt).catch(() => undefined);
    }
  });
}

type Planned = { today: string; plan: unknown[]; ahead: { day: string; plan: unknown[] }[] };

// the day in the person's zone (set from the sealed copy before the pages are restored)
const localDay = (at: Date) => new Intl.DateTimeFormat("en-CA", { timeZone: boot().time_zone }).format(at);

/** A plan kept on an earlier day (the medications): today's part of the days ahead takes its place, so that nothing
 * is ticked off for the wrong day after midnight. Beyond the days kept ahead, no plan. */
export function onToday(data: unknown, now: number): unknown {
  const planned = data as Partial<Planned> | null;
  if (!planned || typeof planned.today !== "string" || !Array.isArray(planned.plan) || !Array.isArray(planned.ahead))
    return data;
  const today = localDay(new Date(now));
  if (planned.today >= today) return data;
  const found = planned.ahead.find((day) => day.day === today);
  return { ...planned, today, plan: found ? found.plan : [], ahead: planned.ahead.filter((day) => day.day > today) };
}

/** Opens the copy into the query cache (only while unlocked). Returns the time of the newest answer. */
export async function restore(client: QueryClient, now = Date.now()): Promise<number> {
  const found = await meta();
  const key = privateKey();
  if (!found || !key) return 0;
  let newest = 0;
  const zone = await store().copy.get(ZONE);
  if (zone) {
    try {
      setZone((await open<{ zone: string }>(key, zone, aad(found.account, ZONE))).zone);
    } catch {
      await store().copy.remove(ZONE);
    }
  }
  for (const stored of await store().copy.keys()) {
    const sealed = await store().copy.get(stored);
    if (!sealed || stored === ZONE) continue;
    try {
      const record = await open<Copy>(key, sealed, aad(found.account, stored));
      if (now - record.at > KEPT_DAYS * DAY) {
        await store().copy.remove(stored);
        continue;
      }
      client.setQueryData(record.key, onToday(record.data, now), { updatedAt: record.at });
      newest = Math.max(newest, record.at);
    } catch {
      await store().copy.remove(stored); // not openable with this key: of no use any more
    }
  }
  return newest;
}
