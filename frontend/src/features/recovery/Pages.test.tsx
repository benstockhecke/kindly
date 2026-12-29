import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Recovery } from "./api";
import { recoveryPlanRoute, recoveryRoute } from "./route";

// Synthetic: two days of the course, a plan not yet written.
const overview: Recovery = {
  cravings: [
    { value: 0, label: "keins" },
    { value: 3, label: "3" },
    { value: 5, label: "sehr stark" },
  ],
  has_plan: false,
  course: [
    { day: "Sa 12.12.", text: "nicht konsumiert · Verlangen 2" },
    { day: "Fr 11.12.", text: "–" },
  ],
};
const sections = [
  { key: "signs", label: "Meine Warnzeichen", value: "Synthetic sign" },
  { key: "people", label: "Wen ich anrufen kann", value: "" },
];
const calls: { method: string; url: string; body: unknown }[] = [];
let fail = false;

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([recoveryRoute(root), recoveryPlanRoute(root)]),
    history: createMemoryHistory({ initialEntries: [at] }),
    trailingSlash: "always",
  });
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queries}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}
const sent = () => calls.filter((call) => call.method !== "GET");

beforeEach(() => {
  calls.length = 0;
  fail = false;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      if (fail) return new Response("{}", { status: 500, headers: { "Content-Type": "application/json" } });
      const answer =
        request.method !== "GET"
          ? { saved: true, said: [{ level: "success", text: "Notiert.", html: false }] }
          : request.url.endsWith("/plan")
            ? sections
            : overview;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the recovery plan", () => {
  it("takes one tap for the craving and one for whether they used, and describes the days as they were", async () => {
    page("/recovery/");
    fireEvent.click(await screen.findByRole("button", { name: "sehr stark" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.body).toEqual({ craving: 5 });
    await waitFor(() => expect((screen.getByRole("button", { name: "ja" }) as HTMLButtonElement).disabled).toBe(false));
    fireEvent.click(screen.getByRole("button", { name: "ja" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.body).toEqual({ used: true });
    expect(screen.getByText("Sa 12.12.: nicht konsumiert · Verlangen 2")).toBeTruthy();
    expect(screen.getByText(/ein Ausrutscher gehört zu vielen Wegen/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Meinen Plan schreiben" }).getAttribute("href")).toBe("/recovery/plan/");
  });

  it("keeps the plan in the person's own words", async () => {
    setBoot({ formal: true });
    page("/recovery/plan/");
    const signs = (await screen.findByLabelText("Meine Warnzeichen")) as HTMLTextAreaElement;
    expect(signs.value).toBe("Synthetic sign");
    expect(screen.queryByText(/verschlüsselt/)).toBeNull(); // no reassurance that unsettles (ADR-0168)
    fireEvent.change(screen.getByLabelText("Wen ich anrufen kann"), { target: { value: "Synthetic friend" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.body).toEqual({ sections: { signs: "Synthetic sign", people: "Synthetic friend" } });
    expect(screen.getByRole("link", { name: "← Mein Weg" }).getAttribute("aria-current")).toBeNull();
  });

  it("keeps the emergency line when nothing loads", async () => {
    fail = true;
    page("/recovery/plan/");
    expect(await screen.findByText("Die Seite konnte nicht geladen werden.")).toBeTruthy();
    expect(screen.getByText(/Im Notfall: 112/)).toBeTruthy();
  });
});
