// The passkey that unlocks offline use on this device (ADR-0163): setting it up, unlocking, locking, deleting.
// The passkey's PRF secret never leaves this module; the device's private key lives only in memory, and only while
// unlocked.
import { boot } from "../boot";
import { fromB64, newDeviceKeys, random, toB64, unwrap, wrap, wrappingKey } from "./crypto";
import { type Meta, metaKey, store } from "./store";

export const VALID_DAYS = 30; // without contact to the server, unlocking stops after this
const DAY = 86_400_000;
const TIMEOUT = 60_000;

export type Why = "unsupported" | "cancelled" | "no-prf" | "failed";

export class VaultError extends Error {
  constructor(readonly why: Why) {
    super(why);
  }
}

let unlockedKey: CryptoKey | null = null;
const listeners = new Set<() => void>();

function changed(): void {
  for (const listener of listeners) listener();
}

/** Called whenever the vault is unlocked, locked or deleted. */
export function onChange(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** Whether this browser can do passkeys at all; whether it can do PRF shows only when setting up. */
export function supported(): boolean {
  return (
    typeof window !== "undefined" &&
    window.isSecureContext &&
    typeof PublicKeyCredential !== "undefined" &&
    Boolean(navigator.credentials)
  );
}

export async function meta(): Promise<Meta | undefined> {
  return store().meta.get(metaKey);
}

export const expired = (found: Meta, now = Date.now()): boolean => now - found.refreshed > VALID_DAYS * DAY;
export const unlocked = (): boolean => unlockedKey !== null;
export const privateKey = (): CryptoKey | null => unlockedKey;

const aadOf = (found: Pick<Meta, "account" | "device">) => `kindly-offline-v1|${found.account}|${found.device}`;

function prfOf(credential: Credential | null): ArrayBuffer | null {
  const results = (credential as PublicKeyCredential | null)?.getClientExtensionResults() as
    | { prf?: { enabled?: boolean; results?: { first?: ArrayBuffer } } }
    | undefined;
  return results?.prf?.results?.first ?? null;
}

async function ask(credential: Uint8Array<ArrayBuffer>, prfSalt: Uint8Array<ArrayBuffer>): Promise<ArrayBuffer> {
  let answer: Credential | null;
  try {
    answer = await navigator.credentials.get({
      publicKey: {
        challenge: random(32), // nothing is signed for a server: the passkey only gives its secret
        rpId: window.location.hostname,
        allowCredentials: [{ type: "public-key", id: credential }],
        userVerification: "required",
        timeout: TIMEOUT,
        extensions: { prf: { eval: { first: prfSalt } } } as AuthenticationExtensionsClientInputs,
      },
    });
  } catch {
    throw new VaultError("cancelled");
  }
  const secret = prfOf(answer);
  if (!secret) throw new VaultError("no-prf");
  return secret;
}

/** Sets up offline use on this device: a passkey with PRF, a key pair, its private key wrapped. Returns the meta. */
export async function setUp(device: string, label: string): Promise<Meta> {
  if (!supported()) throw new VaultError("unsupported");
  const account = boot().account;
  let created: Credential | null;
  try {
    created = await navigator.credentials.create({
      publicKey: {
        rp: { id: window.location.hostname, name: boot().brand },
        user: { id: random(16), name: label, displayName: label },
        challenge: random(32),
        pubKeyCredParams: [
          { type: "public-key", alg: -7 },
          { type: "public-key", alg: -257 },
        ],
        authenticatorSelection: { userVerification: "required", residentKey: "preferred" },
        timeout: TIMEOUT,
        extensions: { prf: {} } as AuthenticationExtensionsClientInputs,
      },
    });
  } catch {
    throw new VaultError("cancelled");
  }
  const enabled = (
    (created as PublicKeyCredential | null)?.getClientExtensionResults() as { prf?: { enabled?: boolean } } | undefined
  )?.prf?.enabled;
  if (!created || enabled === false) throw new VaultError("no-prf");
  const credential = new Uint8Array((created as PublicKeyCredential).rawId);
  const prfSalt = random(32);
  const wrapSalt = random(32);
  const secret = await ask(credential, prfSalt);
  const keys = await newDeviceKeys();
  const found: Meta = {
    version: 1,
    account,
    device,
    credential: toB64(credential),
    prfSalt: toB64(prfSalt),
    wrapSalt: toB64(wrapSalt),
    publicKey: keys.publicKey,
    wrapped: { iv: "", ct: "" },
    created: Date.now(),
    refreshed: Date.now(),
    pending: 0,
  };
  try {
    found.wrapped = await wrap(await wrappingKey(secret, wrapSalt), keys.privateKey, aadOf(found));
  } finally {
    new Uint8Array(keys.privateKey).fill(0);
    new Uint8Array(secret).fill(0);
  }
  await store().meta.put(metaKey, found);
  changed();
  return found;
}

/** Unlocks with the passkey: the private key stays in memory until ``lock``. */
export async function unlock(): Promise<void> {
  const found = await meta();
  if (!found) throw new VaultError("unsupported");
  if (expired(found)) {
    await wipe();
    throw new VaultError("failed");
  }
  const secret = await ask(fromB64(found.credential), fromB64(found.prfSalt));
  try {
    unlockedKey = await unwrap(await wrappingKey(secret, fromB64(found.wrapSalt)), found.wrapped, aadOf(found));
  } catch {
    throw new VaultError("failed");
  } finally {
    new Uint8Array(secret).fill(0);
  }
  changed();
}

export function lock(): void {
  if (!unlockedKey) return;
  unlockedKey = null;
  changed();
}

/** Deletes everything of offline use on this device. The passkey stays in the person's password manager; it holds
 * no data and opens nothing any more. */
export async function wipe(): Promise<void> {
  unlockedKey = null;
  await store().wipe();
  changed();
}

/** After a contact with the server: the 30 days start again. */
export async function touched(now = Date.now()): Promise<void> {
  const found = await meta();
  if (found) await store().meta.put(metaKey, { ...found, refreshed: now });
}

export async function setPending(count: number): Promise<void> {
  const found = await meta();
  if (found && found.pending !== count) {
    await store().meta.put(metaKey, { ...found, pending: count });
    changed();
  }
}

export { aadOf };
