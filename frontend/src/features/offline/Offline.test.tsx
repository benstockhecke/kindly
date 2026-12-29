import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRoute, createRouter, Outlet } from "@tanstack/react-router";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import routes from "../../../../shared/routes.json";
import { setBoot } from "../../app/boot";
import { keep } from "../../app/offline/copy";
import { queue } from "../../app/offline/outbox";
import { memoryStore, useStore } from "../../app/offline/store";
import { lock, meta, setUp } from "../../app/offline/vault";
import { deviceLabel } from "./api";
import { AWAY, NAV, OfflineApp } from "./OfflineApp";
import { OutboxBar } from "./OutboxBar";
import { SetupPage } from "./SetupPage";

// A passkey with PRF, as a platform authenticator gives it (synthetic secret per salt).
let prfOn = true;
function fakePasskey() {
  vi.stubGlobal("PublicKeyCredential", class {});
  Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
  Object.defineProperty(navigator, "credentials", {
    configurable: true,
    value: {
      create: vi.fn(async () => ({
        rawId: new Uint8Array([7]).buffer,
        getClientExtensionResults: () => ({ prf: { enabled: prfOn } }),
      })),
      get: vi.fn(async (options: CredentialRequestOptions) => {
        const asked = options.publicKey?.extensions as { prf: { eval: { first: BufferSource } } } | undefined;
        const secret = asked ? await crypto.subtle.digest("SHA-256", asked.prf.eval.first) : null;
        return { getClientExtensionResults: () => (prfOn && secret ? { prf: { results: { first: secret } } } : {}) };
      }),
    },
  });
}

const calls: { method: string; url: string; body: unknown }[] = [];
function fakeServer() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: Request | string, init?: RequestInit) => {
      const request = typeof input === "string" ? new Request(new URL(input, "http://localhost"), init) : input;
      const text = request.method === "GET" ? "" : await request.clone().text();
      const url = new URL(request.url).pathname;
      calls.push({ method: request.method, url, body: text ? JSON.parse(text) : null });
      let answer: unknown = { saved: true, said: [] };
      if (url.endsWith("/offline/devices") && request.method === "GET")
        answer = [{ device: "other", label: "iPad · Safari", created: "01.12.2026 08:00", seen: "10.12.2026 09:00" }];
      else if (url.endsWith("/offline/devices")) answer = { state: "ok" };
      else if (url.endsWith("/offline/csrf")) answer = { csrf: "c" };
      else if (request.method === "GET") answer = {};
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
}

function shown(page: React.ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{page}</QueryClientProvider>);
}

beforeEach(() => {
  calls.length = 0;
  prfOn = true;
  useStore(memoryStore());
  setBoot({ account: "acct-1", offline_use: true, brand: "kindly", csrf: "c" });
  fakePasskey();
  fakeServer();
});
afterEach(() => {
  lock();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("the page Use offline", () => {
  it("sets this device up, tells the server, and says what lies on the device", async () => {
    shown(<SetupPage />);
    expect(screen.getByText(/verschlüsselt/)).toBeTruthy();
    fireEvent.click(await screen.findByRole("button", { name: "Auf diesem Gerät einrichten" }));
    expect(await screen.findByRole("heading", { name: "Auf diesem Gerät eingerichtet" })).toBeTruthy();
    const registered = calls.find((call) => call.method === "POST" && call.url.endsWith("/offline/devices"));
    expect(registered?.body).toMatchObject({ device: (await meta())?.device });
    expect(screen.getByText("iPad · Safari")).toBeTruthy(); // the other devices, to remove from here
  });

  it("keeps nothing when the passkey cannot give a key", async () => {
    prfOn = false;
    shown(<SetupPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Auf diesem Gerät einrichten" }));
    expect(await screen.findByText(/die Erweiterung PRF fehlt/)).toBeTruthy();
    expect(await meta()).toBeUndefined();
    expect(calls.some((call) => call.method === "POST" && call.url.endsWith("/offline/devices"))).toBe(false);
  });

  it("removes this device after asking once more", async () => {
    await setUp("dev-1", "kindly offline");
    shown(<SetupPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Auf diesem Gerät entfernen" }));
    expect(screen.getByText(/Wartende Einträge gehen dabei verloren/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Ja, löschen" }));
    expect(await screen.findByText("Entfernt. Auf diesem Gerät liegt nichts mehr davon.")).toBeTruthy();
    expect(await meta()).toBeUndefined();
    expect(calls.some((call) => call.method === "DELETE" && call.url.endsWith("/offline/devices/dev-1"))).toBe(true);
  });

  it("is not offered to an account that may not use it", () => {
    setBoot({ offline_use: false });
    shown(<SetupPage />);
    expect(screen.getByText("Offline nutzen gibt es nur im eigenen Bereich einer Person.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Auf diesem Gerät einrichten" })).toBeNull();
  });

  it("names a device by what its browser says, nothing more", () => {
    expect(
      deviceLabel(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 Version/18.1 Mobile/15E148 Safari/604.1",
      ),
    ).toBe("iPhone · Safari");
    expect(deviceLabel("Mozilla/5.0 (Linux; Android 15) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36")).toBe(
      "Android · Chrome",
    );
  });
});

function testRouter() {
  const root = createRootRoute({ component: Outlet });
  const meds = createRoute({
    getParentRoute: () => root,
    path: "/meds/",
    component: function Meds() {
      const query = useQuery({
        queryKey: ["meds", "list", "medication"],
        queryFn: async () => ({ plan: [] as { label: string }[] }),
      });
      return <p>{query.data?.plan.map((p) => p.label).join(", ") || "leer"}</p>;
    },
  });
  return createRouter({
    routeTree: root.addChildren([meds]),
    history: createMemoryHistory({ initialEntries: ["/meds/"] }),
    trailingSlash: "always",
  });
}

describe("the app without a network", () => {
  it("leads only to addresses of the app", () => {
    const known = (routes as { path: string }[]).map((route) => route.path);
    expect(NAV.map(([path]) => path).filter((path) => !known.includes(path))).toEqual([]);
  });

  beforeEach(() => setBoot({ offline: true, account: "", offline_use: true, brand: "kindly", csrf: "" }));

  it("says that nothing is lost where the device is not set up, with help in a crisis when switched on", async () => {
    render(<OfflineApp client={new QueryClient()} router={testRouter()} />);
    expect(await screen.findByRole("heading", { name: "Keine Verbindung" })).toBeTruthy();
    expect(screen.getByText(/künftig auch ohne Verbindung/)).toBeTruthy();
    expect(screen.queryByRole("link", { name: "112" })).toBeNull(); // KINDLY_CRISIS_HINTS off (ADR-0168)
    cleanup();
    setBoot({ offline: true, account: "", offline_use: true, brand: "kindly", csrf: "", crisis_hints: true });
    render(<OfflineApp client={new QueryClient()} router={testRouter()} />);
    expect((await screen.findByRole("link", { name: "112" })).getAttribute("href")).toBe("tel:112");
  });

  it("stays locked until the passkey opens the copy, then shows what was kept, and locks again after a while away", async () => {
    setBoot({ offline: false, account: "acct-1", offline_use: true });
    await setUp("dev-1", "kindly offline");
    await keep(["meds", "list", "medication"], { plan: [{ label: "Synthetol 50 mg" }] });
    await queue("POST", "/api/v1/mind/moment", { ratings: {} });
    setBoot({ offline: true, account: "", offline_use: true, brand: "kindly", csrf: "" });
    const client = new QueryClient({
      defaultOptions: { queries: { staleTime: Number.POSITIVE_INFINITY, retry: false } },
    });
    render(<OfflineApp client={client} router={testRouter()} />);
    expect(await screen.findByRole("heading", { name: "Gesperrt" })).toBeTruthy();
    expect(screen.getByText("1 Eintrag ohne Verbindung wartet")).toBeTruthy();
    expect(screen.queryByText("Synthetol 50 mg")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Entsperren" }));
    expect(await screen.findByText("Synthetol 50 mg")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Medikamente" }).getAttribute("href")).toBe("/medications/");
    vi.useFakeTimers({ shouldAdvanceTime: true });
    Object.defineProperty(document, "visibilityState", { value: "hidden", configurable: true });
    act(() => {
      document.dispatchEvent(new Event("visibilitychange"));
    });
    await act(async () => {
      await vi.advanceTimersByTimeAsync(AWAY + 100);
    });
    Object.defineProperty(document, "visibilityState", { value: "visible", configurable: true });
    await waitFor(() => expect(screen.getByRole("heading", { name: "Gesperrt" })).toBeTruthy());
    expect(screen.queryByText("Synthetol 50 mg")).toBeNull();
    expect(client.getQueryData(["meds", "list", "medication"])).toBeUndefined(); // nothing stays in memory
  });
});

describe("waiting entries while online", () => {
  it("are named, and sent after the passkey", async () => {
    await setUp("dev-1", "kindly offline");
    await queue("POST", "/api/v1/mind/moment", { ratings: {} });
    await queue("POST", "/api/v1/mind/moment", { ratings: {} });
    shown(<OutboxBar />);
    expect(await screen.findByText(/2 Einträge ohne Verbindung warten/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Entsperren und senden" }));
    expect(await screen.findByText(/2 gesendet\./)).toBeTruthy();
    expect(calls.filter((call) => call.url.endsWith("/mind/moment"))).toHaveLength(2);
    expect((await meta())?.pending).toBe(0);
  });
});
