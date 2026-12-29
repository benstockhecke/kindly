// The only place of the app that touches IndexedDB (ADR-0163; tests/rules.test.ts). Three shelves: "meta" (what is
// needed to unlock and to say how much waits: no health data), "copy" (sealed answers of the API) and "outbox"
// (sealed entries made without a network). Only ``Sealed`` values go onto the last two.
import type { Sealed } from "./crypto";

export interface Meta {
  version: 1;
  account: string; // the tag of the account (core/spa.py: offline_boot), not its id
  device: string; // the device's id at the server (offline/api.py)
  credential: string; // the passkey's id, base64
  prfSalt: string;
  wrapSalt: string;
  publicKey: string; // spki, base64: open on purpose, it only seals
  wrapped: { iv: string; ct: string }; // the private key, wrapped with the passkey's secret
  created: number; // ms
  refreshed: number; // the last contact with the server, ms: 30 days later it cannot be unlocked any more
  pending: number; // how many entries wait: the only thing about them that is readable
}

export interface Shelf<T> {
  get(key: string): Promise<T | undefined>;
  put(key: string, value: T): Promise<void>;
  remove(key: string): Promise<void>;
  keys(): Promise<string[]>;
}

export interface Store {
  meta: Shelf<Meta>;
  copy: Shelf<Sealed>;
  outbox: Shelf<Sealed>;
  wipe(): Promise<void>;
}

const NAME = "kindly-offline";
const META_KEY = "meta";

function request<T>(call: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    call.onsuccess = () => resolve(call.result);
    call.onerror = () => reject(call.error);
  });
}

function shelf<T>(db: () => Promise<IDBDatabase>, name: string): Shelf<T> {
  const run = async <R>(mode: IDBTransactionMode, work: (store: IDBObjectStore) => IDBRequest<R>): Promise<R> =>
    request(work((await db()).transaction(name, mode).objectStore(name)));
  return {
    get: (key) => run("readonly", (store) => store.get(key) as IDBRequest<T | undefined>),
    put: async (key, value) => {
      await run("readwrite", (store) => store.put(value, key));
    },
    remove: async (key) => {
      await run("readwrite", (store) => store.delete(key));
    },
    keys: async () => (await run("readonly", (store) => store.getAllKeys())).map(String),
  };
}

let opened: Promise<IDBDatabase> | null = null;

function database(): Promise<IDBDatabase> {
  opened ??= new Promise((resolve, reject) => {
    const call = indexedDB.open(NAME, 1);
    call.onupgradeneeded = () => {
      for (const name of ["meta", "copy", "outbox"]) call.result.createObjectStore(name);
    };
    call.onsuccess = () => resolve(call.result);
    call.onerror = () => reject(call.error);
  });
  return opened;
}

function browserStore(): Store {
  return {
    meta: shelf<Meta>(database, "meta"),
    copy: shelf<Sealed>(database, "copy"),
    outbox: shelf<Sealed>(database, "outbox"),
    wipe: async () => {
      const db = await opened?.catch(() => null);
      db?.close();
      opened = null;
      await request(indexedDB.deleteDatabase(NAME)).catch(() => undefined);
    },
  };
}

/** A store in memory, for tests: the same shelves, nothing in the browser. */
export function memoryStore(): Store & { raw: Map<string, unknown> } {
  const raw = new Map<string, unknown>();
  const memory = <T>(name: string): Shelf<T> => ({
    get: async (key) => raw.get(`${name}/${key}`) as T | undefined,
    put: async (key, value) => {
      raw.set(`${name}/${key}`, structuredClone(value));
    },
    remove: async (key) => {
      raw.delete(`${name}/${key}`);
    },
    keys: async () =>
      [...raw.keys()].filter((key) => key.startsWith(`${name}/`)).map((key) => key.slice(name.length + 1)),
  });
  return { raw, meta: memory("meta"), copy: memory("copy"), outbox: memory("outbox"), wipe: async () => raw.clear() };
}

let current: Store | null = null;

/** The store of this device; in tests one in memory. */
export function store(): Store {
  current ??= typeof indexedDB === "undefined" ? memoryStore() : browserStore();
  return current;
}

export function useStore(other: Store): void {
  current = other;
}

export const metaKey = META_KEY;
