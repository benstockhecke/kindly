// Offline use while online (ADR-0163): at each start of the app on a device that is set up, check that the device
// still belongs to this account and is not removed (else delete everything), keep every answer of the kept
// queries sealed, and fetch the whole package now and every half hour.
import type { QueryClient } from "@tanstack/react-query";
import { boot } from "../boot";
import { follow } from "./copy";
import { setClient } from "./outbox";
import { refreshPackage } from "./package";
import { meta, touched, wipe } from "./vault";

const EVERY = 30 * 60_000;

async function stillMine(device: string): Promise<"ok" | "gone" | "unknown"> {
  try {
    const answer = await fetch(`/api/v1/offline/devices/${device}`, { credentials: "same-origin", redirect: "manual" });
    if (!answer.ok) return "unknown"; // signed out, or no network: decide next time
    const { state } = (await answer.json()) as { state: string };
    return state === "ok" ? "ok" : "gone";
  } catch {
    return "unknown";
  }
}

/** Starts offline use for the online app; returns the function that stops it. */
export async function start(client: QueryClient): Promise<() => void> {
  setClient(client);
  const found = await meta().catch(() => undefined);
  if (!found) return () => {};
  if (!boot().offline_use || found.account !== boot().account) {
    await wipe(); // another account signed in on this device, or one that may not use it
    return () => {};
  }
  const state = await stillMine(found.device);
  if (state === "gone") {
    await wipe(); // removed on the page "Use offline", from here or another device
    return () => {};
  }
  if (state === "ok") await touched();
  const stop = follow(client);
  void refreshPackage(client);
  const timer = window.setInterval(() => void refreshPackage(client), EVERY);
  return () => {
    stop();
    window.clearInterval(timer);
  };
}
