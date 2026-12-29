// The app's only way to the server (ADR-0162): typed from the contract (schema.d.ts, generated from
// shared/openapi.json). The session cookie signs in; changing calls carry the CSRF value. An answer that is not
// the API's (signed out, second factor due, consent missing: the server answers with a page) reloads the page, so
// the server can lead the person where they have to go.
import createClient, { type Middleware } from "openapi-fetch";
import { boot } from "../app/boot";
import { offlineFetch } from "../app/offline/fetch";
import type { paths } from "./schema";

const SAFE = new Set(["GET", "HEAD", "OPTIONS"]);

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

const guard: Middleware = {
  onRequest({ request }) {
    if (!SAFE.has(request.method) && boot().csrf) request.headers.set("X-CSRFToken", boot().csrf);
    return request;
  },
  onResponse({ response }) {
    const left = response.headers.get("X-Session-Left");
    if (left !== null) document.dispatchEvent(new CustomEvent("kindly:session", { detail: Number(left) }));
    const json = (response.headers.get("Content-Type") ?? "").includes("application/json");
    // the offline shell (ADR-0163) has no page of the server to go back to: the caller shows what failed
    if (!boot().offline && (response.status === 401 || response.redirected || (response.ok && !json))) {
      window.location.reload();
      throw new ApiError(response.status, "signed out");
    }
    return response;
  },
};

// the same origin always: the contract's paths start at the root ("/api/v1/...")
export const api = createClient<paths>({
  baseUrl: window.location.origin,
  credentials: "same-origin",
  // looked up at each call, so tests can stand in for the server; a call that may wait is kept when offline
  fetch: (request) => offlineFetch(request),
});
api.use(guard);

/** The data of a call, or an error with the status: for the queries of the features. */
export async function unwrap<T>(call: Promise<{ data?: T; response: Response }>): Promise<T> {
  const { data, response } = await call;
  if (!response.ok || data === undefined) throw new ApiError(response.status, `the server answered ${response.status}`);
  return data;
}
