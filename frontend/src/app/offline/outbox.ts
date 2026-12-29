// Entries made without a network (ADR-0163): sealed at once, sent in order when the network is back. Only a few
// calls may wait: a medication taken or skipped, own values, a diary entry. Each carries its own time and its own
// id (``X-Kindly-Once``), so that the server takes it once and on the right day.
import type { QueryClient } from "@tanstack/react-query";
import { open, seal } from "./crypto";
import { store } from "./store";
import { meta, privateKey, setPending, touched } from "./vault";

export const SENT_DAYS = 14; // older entries are not sent any more
const DAY = 86_400_000;

/** The calls that may wait, by method and path. */
const WAITING: readonly [method: string, path: RegExp, kind: Kind][] = [
  ["POST", /^\/api\/v1\/meds\/[0-9a-f-]{36}\/(taken|skipped)$/, "meds"],
  ["POST", /^\/api\/v1\/health\/own$/, "own"],
  ["POST", /^\/api\/v1\/mind\/moment$/, "diary"],
  ["PUT", /^\/api\/v1\/mind\/review$/, "diary"],
  ["POST", /^\/api\/v1\/illness\/(day|temperature)$/, "illness"],
];

export type Kind = "meds" | "own" | "diary" | "illness";

export interface Entry {
  id: string;
  method: string;
  path: string;
  body: Record<string, unknown>;
  at: number; // ms, when it was entered
  kind: Kind;
}

export function waits(method: string, path: string): Kind | null {
  return WAITING.find(([m, pattern]) => m === method && pattern.test(path))?.[2] ?? null;
}

const pad = (n: number) => String(n).padStart(2, "0");
const localDay = (at: Date) => `${at.getFullYear()}-${pad(at.getMonth() + 1)}-${pad(at.getDate())}`;
const localMinute = (at: Date) => `${localDay(at)}T${pad(at.getHours())}:${pad(at.getMinutes())}`;

/** The time of the entry where the call would otherwise take the time of sending. */
export function stamped(kind: Kind, path: string, body: Record<string, unknown>, at: Date): Record<string, unknown> {
  if (path.endsWith("/moment") && !body.at) return { ...body, at: localMinute(at) };
  if (kind === "meds" && !body.day) return { ...body, day: localDay(at) };
  if (kind === "illness") {
    const day = body.day || localDay(at);
    return path.endsWith("/temperature") && !body.time
      ? { ...body, day, time: localMinute(at).slice(11) }
      : { ...body, day };
  }
  if (kind === "own" && !body.day) return { ...body, day: localDay(at), time: body.time || localMinute(at).slice(11) };
  return body;
}

const aad = (account: string, key: string) => `outbox|${account}|${key}`;

let client: QueryClient | null = null;

/** The query cache, so that a waiting entry shows at once (a medication ticked off). */
export function setClient(queries: QueryClient): void {
  client = queries;
}

function showAtOnce(entry: Entry): void {
  if (!client || entry.kind !== "meds") return;
  const [, , , , uid, action] = entry.path.split("/");
  type Plan = { uid: string; slot: string; state: string }[];
  client.setQueriesData<{ today?: string; plan?: Plan }>({ queryKey: ["meds", "list"] }, (data) => {
    if (!data?.plan || data.today !== entry.body.day) return data;
    return {
      ...data,
      plan: data.plan.map((p) =>
        p.uid === uid && p.slot === entry.body.slot ? { ...p, state: action ?? p.state } : p,
      ),
    };
  });
}

/** Seals an entry to wait; false when this device is not set up for offline use. */
export async function queue(
  method: string,
  path: string,
  body: Record<string, unknown>,
  now = new Date(),
): Promise<boolean> {
  const found = await meta();
  const kind = waits(method, path);
  if (!found || !kind) return false;
  const entry: Entry = {
    id: crypto.randomUUID(),
    method,
    path,
    body: stamped(kind, path, body, now),
    at: now.getTime(),
    kind,
  };
  const key = `${entry.at}-${entry.id}`;
  await store().outbox.put(key, await seal(found.publicKey, entry, aad(found.account, key)));
  await setPending((await store().outbox.keys()).length);
  showAtOnce(entry);
  return true;
}

export async function waiting(): Promise<number> {
  return (await meta())?.pending ?? 0;
}

/** What happened when sending. */
export interface Sent {
  sent: number;
  refused: { kind: Kind; at: number }[]; // the server said no (a medication deleted meanwhile): dropped
  old: number; // older than 14 days: dropped
  said: string[]; // what the server said to entries it took (a value far from the usual, a pointer to help)
  stopped: "signed-out" | "network" | null; // the rest still waits
}

async function token(): Promise<string | null> {
  const answer = await fetch("/api/v1/offline/csrf", { credentials: "same-origin", redirect: "manual" });
  if (!answer.ok) return null;
  return ((await answer.json()) as { csrf: string }).csrf;
}

/** Sends what waits, oldest first (only while unlocked). */
export async function send(now = Date.now()): Promise<Sent> {
  const result: Sent = { sent: 0, refused: [], old: 0, said: [], stopped: null };
  const found = await meta();
  const key = privateKey();
  if (!found || !key) return result;
  let csrf: string | null;
  try {
    csrf = await token();
  } catch {
    return { ...result, stopped: "network" };
  }
  if (!csrf) return { ...result, stopped: "signed-out" };
  await touched();
  for (const stored of (await store().outbox.keys()).sort()) {
    const sealed = await store().outbox.get(stored);
    if (!sealed) continue;
    let entry: Entry;
    try {
      entry = await open<Entry>(key, sealed, aad(found.account, stored));
    } catch {
      await store().outbox.remove(stored);
      continue;
    }
    if (now - entry.at > SENT_DAYS * DAY) {
      await store().outbox.remove(stored);
      result.old += 1;
      continue;
    }
    let answer: Response;
    try {
      answer = await fetch(entry.path, {
        method: entry.method,
        credentials: "same-origin",
        redirect: "manual",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrf, "X-Kindly-Once": entry.id },
        body: JSON.stringify(entry.body),
      });
    } catch {
      result.stopped = "network";
      break;
    }
    if (answer.status === 401 || answer.status === 403 || answer.type === "opaqueredirect") {
      result.stopped = "signed-out";
      break;
    }
    if (answer.status >= 500) {
      result.stopped = "network";
      break;
    }
    await store().outbox.remove(stored);
    if (answer.ok) {
      result.sent += 1;
      const body = (await answer.json().catch(() => ({}))) as { said?: { text: string; html: boolean }[] };
      for (const said of body.said ?? []) if (!said.html) result.said.push(said.text);
    } else result.refused.push({ kind: entry.kind, at: entry.at });
  }
  await setPending((await store().outbox.keys()).length);
  return result;
}

/** The waiting entries, opened (only while unlocked): what they are and when, to show or to drop. */
export async function listed(): Promise<(Entry & { key: string })[]> {
  const found = await meta();
  const key = privateKey();
  if (!found || !key) return [];
  const entries: (Entry & { key: string })[] = [];
  for (const stored of (await store().outbox.keys()).sort()) {
    const sealed = await store().outbox.get(stored);
    if (!sealed) continue;
    try {
      entries.push({ ...(await open<Entry>(key, sealed, aad(found.account, stored))), key: stored });
    } catch {
      await store().outbox.remove(stored);
    }
  }
  return entries;
}

export async function drop(stored: string): Promise<void> {
  await store().outbox.remove(stored);
  await setPending((await store().outbox.keys()).length);
}
