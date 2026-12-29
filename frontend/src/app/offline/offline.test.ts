import { QueryClient } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { boot, setBoot } from "../boot";
import { start } from "./bridge";
import { keep, keepZone, onToday, restore } from "./copy";
import { open, seal } from "./crypto";
import { offlineFetch } from "./fetch";
import { queue, send, setClient, stamped } from "./outbox";
import { memoryStore, useStore } from "./store";
import { lock, meta, setUp, unlock, unlocked, VaultError } from "./vault";

// A passkey as a platform authenticator would act: PRF gives the same secret for the same salt, and another
// secret on another device (``device``).
let device = "device-a";
let prfOn = true;
const UID = "0b9f7c5e-2a59-4b3e-9a39-2a3c8d1e4f10";

async function prf(salt: BufferSource): Promise<ArrayBuffer> {
  const bytes = new Uint8Array([...new TextEncoder().encode(device), ...new Uint8Array(salt as ArrayBuffer)]);
  return crypto.subtle.digest("SHA-256", bytes);
}

function fakePasskey() {
  vi.stubGlobal("PublicKeyCredential", class {});
  Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
  Object.defineProperty(navigator, "credentials", {
    configurable: true,
    value: {
      create: vi.fn(async () => ({
        rawId: new Uint8Array([1, 2, 3]).buffer,
        getClientExtensionResults: () => ({ prf: { enabled: prfOn } }),
      })),
      get: vi.fn(async (options: CredentialRequestOptions) => {
        const asked = options.publicKey?.extensions as { prf: { eval: { first: BufferSource } } } | undefined;
        const secret = asked ? await prf(asked.prf.eval.first) : null;
        return { getClientExtensionResults: () => (prfOn && secret ? { prf: { results: { first: secret } } } : {}) };
      }),
    },
  });
}

let raw: Map<string, unknown>;
const everything = () => JSON.stringify([...raw.entries()]);

beforeEach(() => {
  device = "device-a";
  prfOn = true;
  const memory = memoryStore();
  raw = memory.raw;
  useStore(memory);
  setBoot({ account: "acct-1", offline_use: true, brand: "kindly", time_zone: "Europe/Berlin", csrf: "test-csrf" });
  fakePasskey();
});
afterEach(() => {
  lock();
  vi.unstubAllGlobals();
});

describe("sealing", () => {
  it("opens what was sealed, and only under the same name", async () => {
    const pair = (await crypto.subtle.generateKey({ name: "ECDH", namedCurve: "P-256" }, true, [
      "deriveBits",
    ])) as CryptoKeyPair;
    const publicKey = btoa(
      String.fromCharCode(...new Uint8Array(await crypto.subtle.exportKey("spki", pair.publicKey))),
    );
    const sealed = await seal(publicKey, { pulse: 58 }, "copy|a|x");
    expect(JSON.stringify(sealed)).not.toContain("58");
    expect(await open(pair.privateKey, sealed, "copy|a|x")).toEqual({ pulse: 58 });
    await expect(open(pair.privateKey, sealed, "copy|a|y")).rejects.toThrow();
  });
});

describe("the passkey", () => {
  it("sets up, keeps no secret openly, and unlocks only with the same passkey", async () => {
    const found = await setUp("dev-1", "kindly offline");
    expect(found.account).toBe("acct-1");
    expect(unlocked()).toBe(false);
    await unlock();
    expect(unlocked()).toBe(true);
    lock();
    device = "device-b"; // another passkey's secret
    await expect(unlock()).rejects.toEqual(new VaultError("failed"));
    expect(unlocked()).toBe(false);
  });

  it("refuses a passkey without PRF: nothing is kept", async () => {
    prfOn = false;
    await expect(setUp("dev-1", "kindly offline")).rejects.toEqual(new VaultError("no-prf"));
    expect(await meta()).toBeUndefined();
  });

  it("cannot be unlocked after 30 days without contact, and deletes the copy", async () => {
    await setUp("dev-1", "kindly offline");
    const found = await meta();
    if (!found) throw new Error("set up");
    raw.set("meta/meta", { ...found, refreshed: Date.now() - 31 * 86_400_000 });
    await expect(unlock()).rejects.toEqual(new VaultError("failed"));
    expect(await meta()).toBeUndefined();
  });
});

describe("the copy of answers", () => {
  it("brings the person's time zone, sealed, so that times read as online", async () => {
    await setUp("dev-1", "kindly offline");
    await keepZone("America/New_York");
    expect(everything()).not.toContain("New_York");
    setBoot({ account: "acct-1", offline_use: true, time_zone: "UTC" }); // the offline shell: the device's zone
    await unlock();
    await restore(new QueryClient());
    expect(boot().time_zone).toBe("America/New_York");
  });

  it("is sealed without unlocking and opened into the queries once unlocked", async () => {
    await setUp("dev-1", "kindly offline");
    await keep(["meds", "list", "medication"], {
      today: "2026-12-11",
      plan: [{ label: "Synthetol 50 mg" }],
      ahead: [],
    });
    await keep(["sharing", "overview"], { secret: "not kept" });
    expect(everything()).not.toContain("Synthetol");
    expect(everything()).not.toContain("not kept");
    const client = new QueryClient();
    expect(await restore(client)).toBe(0); // locked: nothing
    await unlock();
    await restore(client, new Date(2026, 11, 11, 12).getTime());
    expect(client.getQueryData(["meds", "list", "medication"])).toMatchObject({ plan: [{ label: "Synthetol 50 mg" }] });
  });

  it("shows today's plan after midnight, from the days kept ahead", () => {
    const kept = {
      today: "2026-12-11",
      plan: [{ slot: "08:00", state: "taken" }],
      ahead: [
        { day: "2026-12-12", plan: [{ slot: "08:00", state: "open" }] },
        { day: "2026-12-13", plan: [] },
      ],
    };
    const next = onToday(kept, new Date(2026, 11, 12, 7).getTime()) as typeof kept;
    expect(next.today).toBe("2026-12-12");
    expect(next.plan).toEqual([{ slot: "08:00", state: "open" }]);
    expect((onToday(kept, new Date(2026, 11, 20, 7).getTime()) as typeof kept).plan).toEqual([]); // beyond: no plan
    expect(onToday(kept, new Date(2026, 11, 11, 20).getTime())).toBe(kept);
  });
});

describe("entries without a network", () => {
  it("carry their own time", () => {
    const at = new Date(2026, 11, 11, 23, 50);
    expect(stamped("diary", "/api/v1/mind/moment", { ratings: {} }, at)).toMatchObject({ at: "2026-12-11T23:50" });
    expect(stamped("meds", `/api/v1/meds/${UID}/taken`, { slot: "20:00" }, at)).toMatchObject({ day: "2026-12-11" });
    expect(stamped("illness", "/api/v1/illness/temperature", { day: "", temperature: "38,2", time: "" }, at)).toEqual({
      day: "2026-12-11",
      temperature: "38,2",
      time: "23:50",
    });
    expect(stamped("illness", "/api/v1/illness/day", { day: "2026-12-10", symptoms: {} }, at)).toMatchObject({
      day: "2026-12-10",
    });
    expect(stamped("diary", "/api/v1/mind/moment", { at: "2026-12-10T08:00" }, at)).toMatchObject({
      at: "2026-12-10T08:00",
    });
  });

  it("are sealed, show at once, and are sent once with their id", async () => {
    await setUp("dev-1", "kindly offline");
    const client = new QueryClient();
    client.setQueryData(["meds", "list", "medication"], {
      today: "2026-12-11",
      plan: [{ uid: UID, slot: "20:00", state: "open" }],
    });
    setClient(client);
    expect(await queue("POST", `/api/v1/meds/${UID}/taken`, { slot: "20:00", day: "2026-12-11" })).toBe(true);
    expect(await queue("POST", "/api/v1/sharing/new", {})).toBe(false); // may not wait
    expect(everything()).not.toContain("20:00");
    expect((await meta())?.pending).toBe(1);
    expect(client.getQueryData(["meds", "list", "medication"])).toMatchObject({ plan: [{ state: "taken" }] });
    const calls: { url: string; init?: RequestInit }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        calls.push({ url, ...(init ? { init } : {}) });
        if (url.endsWith("/csrf")) return new Response(JSON.stringify({ csrf: "fresh" }), { status: 200 });
        return new Response(JSON.stringify({ saved: true, said: [] }), { status: 200 });
      }),
    );
    expect(await send()).toMatchObject({ sent: 0 }); // locked: nothing is sent
    await unlock();
    expect(await send()).toMatchObject({ sent: 1, stopped: null });
    const sent = calls.find((call) => call.url.includes("/meds/"));
    const headers = (sent?.init?.headers ?? {}) as Record<string, string>;
    expect(headers["X-Kindly-Once"]).toMatch(/^[0-9a-f-]{36}$/);
    expect(headers["X-CSRFToken"]).toBe("fresh");
    expect(JSON.parse(String(sent?.init?.body))).toEqual({ slot: "20:00", day: "2026-12-11" });
    expect((await meta())?.pending).toBe(0);
  });

  it("drops what the server refuses, keeps the rest when signed out, and forgets what is older than 14 days", async () => {
    await setUp("dev-1", "kindly offline");
    await queue(
      "POST",
      "/api/v1/health/own",
      { area: "body", day: "2026-12-01", values: {} },
      new Date(Date.now() - 20 * 86_400_000),
    );
    await queue("POST", `/api/v1/meds/${UID}/taken`, { slot: "08:00", day: "2026-12-11" });
    await queue("POST", "/api/v1/mind/moment", { ratings: { "general.mood": 60 } });
    let status = 404;
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) =>
        url.endsWith("/csrf") ? new Response(JSON.stringify({ csrf: "c" })) : new Response("{}", { status: status }),
      ),
    );
    await unlock();
    status = 404;
    const first = await send();
    expect(first.old).toBe(1);
    expect(first.refused).toHaveLength(2);
    expect((await meta())?.pending).toBe(0);
    await queue("POST", "/api/v1/mind/moment", { ratings: {} });
    status = 401;
    expect(await send()).toMatchObject({ sent: 0, stopped: "signed-out" });
    expect((await meta())?.pending).toBe(1);
  });

  it("are kept by the app's fetch when there is no network", async () => {
    await setUp("dev-1", "kindly offline");
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("Failed to fetch");
      }),
    );
    const answer = await offlineFetch(
      new Request("http://localhost/api/v1/mind/moment", { method: "POST", body: JSON.stringify({ ratings: {} }) }),
    );
    expect(answer.ok).toBe(true);
    expect(((await answer.json()) as { said: { text: string }[] }).said[0]?.text).toMatch(
      /Ohne Verbindung gespeichert/,
    );
    await expect(
      offlineFetch(new Request("http://localhost/api/v1/sharing/new", { method: "POST", body: "{}" })),
    ).rejects.toThrow("Failed to fetch");
  });
});

describe("at each start online", () => {
  it("deletes everything when another account signed in, or the device was removed", async () => {
    await setUp("dev-1", "kindly offline");
    setBoot({ account: "acct-2", offline_use: true });
    await start(new QueryClient());
    expect(await meta()).toBeUndefined();
    setBoot({ account: "acct-1", offline_use: true });
    await setUp("dev-1", "kindly offline");
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ state: "removed" }), { status: 200 })),
    );
    await start(new QueryClient());
    expect(await meta()).toBeUndefined();
  });

  it("keeps the 30 days going when the server knows the device", async () => {
    await setUp("dev-1", "kindly offline");
    const found = await meta();
    if (!found) throw new Error("set up");
    raw.set("meta/meta", { ...found, refreshed: 1 });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify({ state: "ok" }), { status: 200 })),
    );
    const stop = await start(new QueryClient());
    stop();
    expect((await meta())?.refreshed).toBeGreaterThan(1);
  });
});
