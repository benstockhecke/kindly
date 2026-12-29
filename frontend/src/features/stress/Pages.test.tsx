import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Exercise, Stress } from "./api";
import { exerciseRoute, exercisesRoute, stressRoute } from "./route";

// Synthetic: four weeks with felt and measured stress, one source, one exercise that helps.
const card = { key: "space", title: "Atemraum", minutes: 3, length: "3 Minuten", summary: "Drei Minuten innehalten." };
const stress: Stress = {
  scale: {
    key: "stress.now",
    text: "Wie gestresst bist du gerade?",
    low: "gar nicht",
    high: "sehr",
    examples: {},
    value: null,
  },
  sources: [
    { key: "work", label: "Arbeit oder Studium" },
    { key: "deadlines", label: "Termindruck" },
  ],
  exercises: [card],
  empty: false,
  felt: "Erlebter Stress: im Mittel 62 von 100 (9 Tage); vier Wochen davor: 55",
  body: "Von der Uhr gemessener Stress: im Mittel 41 von 100 (20 Tage)",
  high: [{ label: "Arbeit oder Studium", count: "3-mal" }],
  high_note: "Aus 3 von 9 Einträgen mit hohem Stress.",
  helps: [{ key: "space", title: "Atemraum", text: "danach im Mittel 3 Punkte ruhiger (von 10, 2-mal bewertet)" }],
  presets: [
    {
      key: "mindful",
      label: "Täglich 10 Minuten Achtsamkeit",
      href: "/goals/experiments/?preset=mindful#new-experiment",
    },
  ],
};
const exercise: Exercise = {
  ...card,
  steps: ["Halte inne.", "Spüre den Atem."],
  origin: "Aus der achtsamkeitsbasierten Therapie.",
  breath: true,
  choices: [1, 3, 5],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Stress = stress;

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([stressRoute(root), exercisesRoute(root), exerciseRoute(root)]),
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
  shown = stress;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      const path = new URL(request.url).pathname;
      const answer =
        request.method !== "GET"
          ? { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] }
          : path.endsWith("/stress")
            ? shown
            : path.endsWith("/calm")
              ? [card]
              : exercise;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("my stress", () => {
  it("shows the last four weeks in the server's words and saves a check-in only with a value", async () => {
    page("/mind/stress/");
    expect(await screen.findByText(stress.felt)).toBeTruthy();
    expect(screen.getByText("(3-mal)")).toBeTruthy();
    expect(screen.getByText(/danach im Mittel 3 Punkte ruhiger/)).toBeTruthy();
    expect(screen.getByText(/nicht, was allgemein wirkt/)).toBeTruthy();
    expect(screen.getByText(/Erlebter und gemessener Stress hängen zusammen/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Atemraum · 3 min" }).getAttribute("href")).toBe(
      "/mind/stress/exercises/space/",
    );
    expect(screen.getByRole("link", { name: "Täglich 10 Minuten Achtsamkeit" }).getAttribute("href")).toBe(
      stress.presets[0]?.href,
    );
    const save = screen.getByRole("button", { name: "Speichern" }) as HTMLButtonElement;
    expect(save.disabled).toBe(true); // the slider was not touched: nothing to save
    fireEvent.change(screen.getByLabelText("Wie gestresst bist du gerade?"), { target: { value: "80" } });
    fireEvent.click(screen.getByLabelText("Termindruck"));
    fireEvent.click(save);
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/mind/moment");
    expect(sent()[0]?.body).toEqual({ ratings: { "stress.now": 80 }, context: ["deadlines"] });
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
  });

  it("says what to do when nothing is noted yet, and offers no exercises without the module", async () => {
    shown = {
      ...stress,
      empty: true,
      felt: "",
      body: "",
      high: [],
      high_note: "",
      helps: [],
      exercises: [],
      presets: [],
    };
    setBoot({ formal: true });
    page("/mind/stress/");
    expect(await screen.findByText(/Notieren Sie ab und zu Ihren Stress/)).toBeTruthy();
    expect(screen.queryByRole("heading", { level: 2, name: "Zur Ruhe kommen" })).toBeNull();
  });
});

describe("the short exercises", () => {
  it("lists them with the note to stop when one makes more restless", async () => {
    page("/mind/stress/exercises/");
    const link = await screen.findByRole("link", { name: /Atemraum/ });
    expect(link.getAttribute("href")).toBe("/mind/stress/exercises/space/");
    expect(screen.getByText(/hör auf, öffne die Augen und atme normal/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "← Mein Stress" }).getAttribute("aria-current")).toBeNull();
  });

  it("runs a quiet timer that can be stopped, and notes the exercise with how tense before and after", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const router = page("/mind/stress/exercises/space/");
    expect(await screen.findByRole("heading", { level: 1, name: "Atemraum" })).toBeTruthy();
    expect(screen.getByText("Spüre den Atem.")).toBeTruthy();
    expect(document.querySelector(".breath")?.className).toBe("breath is-paused"); // never starts by itself
    expect(screen.getByText(/Aufhören ist immer in Ordnung/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Minuten"), { target: { value: "1" } });
    const starts = screen.getAllByRole("button", { name: "Starten" });
    fireEvent.click(starts[starts.length - 1] as HTMLElement);
    expect(document.querySelector(".calm-clock")?.textContent).toBe("1:00");
    act(() => {
      vi.advanceTimersByTime(2000);
    });
    expect(document.querySelector(".calm-clock")?.textContent).toBe("0:58");
    fireEvent.click(screen.getByRole("button", { name: "Zeit anhalten" }));
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    expect(document.querySelector(".calm-clock")?.textContent).toBe("0:58");
    const starts2 = screen.getAllByRole("button", { name: "Starten" });
    fireEvent.click(starts2[starts2.length - 1] as HTMLElement);
    act(() => {
      vi.advanceTimersByTime(60000);
    });
    expect(screen.getByText("Die Zeit ist um. Nimm dir einen Moment, bevor du weitermachst.")).toBeTruthy();
    vi.useRealTimers();
    fireEvent.click(screen.getAllByLabelText("7")[0] as HTMLElement);
    fireEvent.click(screen.getAllByLabelText("4")[1] as HTMLElement);
    fireEvent.click(screen.getByRole("button", { name: "Fertig" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain("/api/v1/mind/calm/space");
    expect(sent()[0]?.body).toEqual({ minutes: 1, before: 7, after: 4 });
    await waitFor(() => expect(router.state.location.pathname).toBe("/mind/stress/"));
  });
});
