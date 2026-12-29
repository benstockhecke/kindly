// The cryptography of offline use (ADR-0163), with the browser's own WebCrypto only.
//
// Each device has its own key pair (ECDH P-256). Anything kept in the device is sealed to the device's public key:
// a one-time key pair, ECDH, HKDF-SHA-256, AES-256-GCM. Sealing needs only the public key, so the app can keep a
// copy while online without asking for the passkey. Opening needs the private key, which lies in the device only
// wrapped with a key derived from the passkey's PRF secret.

const SEAL_INFO = "kindly offline seal v1";
const WRAP_INFO = "kindly offline wrap v1";
const CURVE: EcKeyImportParams = { name: "ECDH", namedCurve: "P-256" };

/** Encrypted bytes as the device keeps them: nothing of the content is readable. */
export interface Sealed {
  epk: string; // the one-time public key, raw, base64
  iv: string;
  ct: string;
}

export const toB64 = (bytes: ArrayBuffer | Uint8Array): string => {
  const view = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let text = "";
  for (const byte of view) text += String.fromCharCode(byte);
  return btoa(text);
};

export const fromB64 = (text: string): Uint8Array<ArrayBuffer> => {
  const raw = atob(text);
  const bytes = new Uint8Array(new ArrayBuffer(raw.length));
  for (let n = 0; n < raw.length; n += 1) bytes[n] = raw.charCodeAt(n);
  return bytes;
};

export const random = (length: number): Uint8Array<ArrayBuffer> =>
  crypto.getRandomValues(new Uint8Array(new ArrayBuffer(length)));
const encode = (text: string): Uint8Array<ArrayBuffer> => {
  const bytes = new TextEncoder().encode(text);
  const copy = new Uint8Array(new ArrayBuffer(bytes.length));
  copy.set(bytes);
  return copy;
};

async function hkdf(secret: BufferSource, salt: BufferSource, info: string): Promise<CryptoKey> {
  const base = await crypto.subtle.importKey("raw", secret, "HKDF", false, ["deriveKey"]);
  return crypto.subtle.deriveKey(
    { name: "HKDF", hash: "SHA-256", salt, info: encode(info) },
    base,
    { name: "AES-GCM", length: 256 },
    false,
    ["encrypt", "decrypt"],
  );
}

/** A new key pair for this device: the public key to keep open, the private one to wrap at once. */
export async function newDeviceKeys(): Promise<{ publicKey: string; privateKey: ArrayBuffer }> {
  const pair = (await crypto.subtle.generateKey(CURVE, true, ["deriveBits"])) as CryptoKeyPair;
  const [publicKey, privateKey] = await Promise.all([
    crypto.subtle.exportKey("spki", pair.publicKey),
    crypto.subtle.exportKey("pkcs8", pair.privateKey),
  ]);
  return { publicKey: toB64(publicKey), privateKey };
}

/** The key that wraps the private key, from the passkey's PRF secret. */
export function wrappingKey(prfSecret: ArrayBuffer, salt: Uint8Array<ArrayBuffer>): Promise<CryptoKey> {
  return hkdf(prfSecret, salt, WRAP_INFO);
}

export async function wrap(key: CryptoKey, privateKey: ArrayBuffer, aad: string): Promise<{ iv: string; ct: string }> {
  const iv = random(12);
  const ct = await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: encode(aad) }, key, privateKey);
  return { iv: toB64(iv), ct: toB64(ct) };
}

/** The device's private key, usable but never exportable again. Fails when the passkey's secret is not the one. */
export async function unwrap(key: CryptoKey, wrapped: { iv: string; ct: string }, aad: string): Promise<CryptoKey> {
  const pkcs8 = await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: fromB64(wrapped.iv), additionalData: encode(aad) },
    key,
    fromB64(wrapped.ct),
  );
  try {
    return await crypto.subtle.importKey("pkcs8", pkcs8, CURVE, false, ["deriveBits"]);
  } finally {
    new Uint8Array(pkcs8).fill(0);
  }
}

async function sealingKey(
  privateKey: CryptoKey,
  publicKey: CryptoKey,
  salt: Uint8Array<ArrayBuffer>,
): Promise<CryptoKey> {
  const shared = await crypto.subtle.deriveBits({ name: "ECDH", public: publicKey }, privateKey, 256);
  return hkdf(shared, salt, SEAL_INFO);
}

/** Seals a value to the device's public key. ``aad``: what it belongs to; opened under another name, it fails. */
export async function seal(devicePublic: string, value: unknown, aad: string): Promise<Sealed> {
  const target = await crypto.subtle.importKey("spki", fromB64(devicePublic), CURVE, false, []);
  const once = (await crypto.subtle.generateKey(CURVE, true, ["deriveBits"])) as CryptoKeyPair;
  const epk = new Uint8Array(await crypto.subtle.exportKey("raw", once.publicKey));
  const key = await sealingKey(once.privateKey, target, epk);
  const iv = random(12);
  const ct = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv, additionalData: encode(aad) },
    key,
    encode(JSON.stringify(value)),
  );
  return { epk: toB64(epk), iv: toB64(iv), ct: toB64(ct) };
}

/** Opens a sealed value with the device's private key (only while unlocked). */
export async function open<T>(devicePrivate: CryptoKey, sealed: Sealed, aad: string): Promise<T> {
  const epk = fromB64(sealed.epk);
  const once = await crypto.subtle.importKey("raw", epk, CURVE, false, []);
  const key = await sealingKey(devicePrivate, once, epk);
  const plain = await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: fromB64(sealed.iv), additionalData: encode(aad) },
    key,
    fromB64(sealed.ct),
  );
  return JSON.parse(new TextDecoder().decode(plain)) as T;
}
