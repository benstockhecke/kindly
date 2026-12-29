// The app's way to the network when offline use is set up (ADR-0163): a call that may wait (outbox.ts) and that
// cannot reach the server is sealed and answered at once, as if the server had taken it. Every other call goes its
// usual way and fails as before.
import { boot } from "../boot";
import { translator } from "../i18n";
import { messages } from "../messages";
import { queue, waits } from "./outbox";

const t = translator(messages);

function accepted(): Response {
  const said = [{ level: "info", text: t("offlineQueued"), html: false }];
  return new Response(JSON.stringify({ saved: true, said, errors: {} }), {
    headers: { "Content-Type": "application/json" },
  });
}

async function tryQueue(request: Request): Promise<Response | null> {
  const path = new URL(request.url).pathname;
  if (!waits(request.method, path)) return null;
  const body = (await request
    .clone()
    .json()
    .catch(() => ({}))) as Record<string, unknown>;
  return (await queue(request.method, path, body)) ? accepted() : null;
}

export async function offlineFetch(request: Request): Promise<Response> {
  if (boot().offline || (typeof navigator !== "undefined" && navigator.onLine === false)) {
    const queued = await tryQueue(request);
    if (queued) return queued;
  }
  try {
    return await globalThis.fetch(request);
  } catch (problem) {
    const queued = await tryQueue(request).catch(() => null);
    if (queued) return queued;
    throw problem;
  }
}
