import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AdviceWidget } from "./AdviceWidget";
import type { BodyOf } from "./api";

const base: BodyOf<"advice"> = {
  kind: "advice",
  on: true,
  ready: true,
  running: false,
  horizon: "today",
  asked: true,
  items: [],
  at: null,
  settings: "/assistant/settings/#morning",
};

function show(body: BodyOf<"advice">) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <AdviceWidget body={body} />
    </QueryClientProvider>,
  );
}

describe("the assistant's recommendations", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows what to do at a glance and why below it, with when it was made", () => {
    show({
      ...base,
      at: "2026-12-13T07:12:00+01:00",
      items: [
        {
          title: "Früh ins Bett",
          text: "Die letzten Nächte waren kurz: 6,1 Stunden im Schnitt.",
          cancel: [],
          removed: [],
        },
      ],
    });
    expect(screen.getByText(/Stand 13\.12\.2026/)).toBeTruthy();
    expect(screen.getByText("Früh ins Bett").tagName).toBe("STRONG");
    expect(screen.getByText(/6,1 Stunden/).className).toBe("advice-why");
  });

  it("says when its horizon is switched off in the settings", () => {
    show({ ...base, horizon: "week", asked: false });
    expect(screen.getByText(/für diesen Zeitraum/i)).toBeTruthy();
  });

  it("points to the settings while it is off or has no key", () => {
    show({ ...base, on: false });
    expect(screen.getByText(/Schalte die morgendliche Analyse/)).toBeTruthy();
    show({ ...base, ready: false });
    expect(screen.getByText(/braucht der Assistent erst deinen API-Schlüssel/)).toBeTruthy();
  });

  it("starts an analysis by hand, and says while it runs", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        calls.push(request.url);
        return new Response(JSON.stringify({ started: true }), { headers: { "Content-Type": "application/json" } });
      }),
    );
    show(base);
    expect(screen.getByText(/Noch keine Empfehlung/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Jetzt analysieren" }));
    await waitFor(() => expect(calls.some((url) => url.includes("/api/v1/home/advice"))).toBe(true));
    show({ ...base, running: true });
    expect(screen.getByRole("status").textContent).toContain("analysiert gerade");
  });

  it("removes the appointments of a recommendation from the calendar only after asking", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        calls.push(`${request.method} ${new URL(request.url).pathname} ${await request.clone().text()}`);
        return new Response(JSON.stringify({ saved: true, said: [] }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }),
    );
    show({
      ...base,
      items: [
        {
          title: "Krafttraining heute ausfallen lassen",
          text: "Ein ruhiger Tag.",
          cancel: [
            { ref: "aaaaaaaaaaaa", title: "Anfahrt", when: "Mo 02.11. 17:30–18:00" },
            { ref: "bbbbbbbbbbbb", title: "Krafttraining", when: "Mo 02.11. 18:00–19:00" },
          ],
          removed: [],
        },
      ],
    });
    fireEvent.click(screen.getByRole("button", { name: "Aus dem Kalender entfernen" }));
    expect(calls).toEqual([]); // nothing is deleted before the answer
    expect(screen.getByText("Anfahrt")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Entfernen", hidden: true }));
    await waitFor(() => expect(calls.length).toBe(1));
    expect(calls[0]).toContain("POST /api/v1/home/advice/remove");
    expect(calls[0]).toContain('"refs":["aaaaaaaaaaaa","bbbbbbbbbbbb"]');
  });

  it("shows a recommendation whose appointments were removed as done, without the button", () => {
    show({
      ...base,
      items: [
        {
          title: "Werkstatt heute auslassen",
          text: "Beispieltext.",
          cancel: [],
          removed: [{ ref: "cccccccccccc", title: "Werkstatt", when: "Mo 02.11. 16:30–18:00" }],
        },
      ],
    });
    expect(screen.getByText("Erledigt: aus dem Kalender entfernt (Werkstatt)")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Aus dem Kalender entfernen" })).toBeNull();
    expect(document.querySelector(".advice-item--done")).toBeTruthy();
  });
});
