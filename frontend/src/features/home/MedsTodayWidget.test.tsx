import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MedsTodayWidget } from "./MedsTodayWidget";

// Synthetic: two planned intakes, one taken by itself (taken unless the person says otherwise), one supplement.
const UID = "9b2f6c1e-1111-4222-8333-444455556666";
const body = {
  kind: "meds_today" as const,
  today: "2026-12-15",
  href: "/medications/",
  lines: [
    {
      uid: UID,
      slot: "07:00",
      label: "Synthetol 50 mg",
      dose: "1 Tablette",
      supplement: false,
      state: "taken" as const,
      assumed: true,
      later: false,
    },
    {
      uid: UID,
      slot: "20:00",
      label: "Synthetol 50 mg",
      dose: "1 Tablette",
      supplement: false,
      state: "open" as const,
      assumed: false,
      later: true,
    },
    {
      uid: UID,
      slot: "08:00",
      label: "Synthetisches Vitamin D",
      dose: "",
      supplement: true,
      state: "skipped" as const,
      assumed: false,
      later: false,
    },
  ],
};

function show(widget: React.ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{widget}</QueryClientProvider>);
}

describe("medications today (request, 2026-12-15", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("ticks off with one tap; one taken by itself offers only 'forgotten'", async () => {
    const calls: { url: string; body: unknown }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        calls.push({ url: request.url, body: await request.clone().json() });
        return new Response(JSON.stringify({ saved: true, said: [] }), {
          headers: { "Content-Type": "application/json" },
        });
      }),
    );
    show(<MedsTodayWidget body={body} />);
    expect(screen.getByText("gilt als genommen")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Rückgängig: 07:00 Synthetol 50 mg" })).toBeNull();
    expect(screen.getByText("Nahrungsergänzung", { exact: false })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Genommen: 20:00 Synthetol 50 mg" }));
    fireEvent.click(screen.getByRole("button", { name: "Vergessen: 07:00 Synthetol 50 mg" }));
    fireEvent.click(screen.getByRole("button", { name: "Rückgängig: 08:00 Synthetisches Vitamin D" }));
    await waitFor(() => expect(calls.length).toBe(3));
    expect(calls.map((c) => new URL(c.url).pathname)).toEqual([
      `/api/v1/meds/${UID}/taken`,
      `/api/v1/meds/${UID}/skipped`,
      `/api/v1/meds/${UID}/open`,
    ]);
    expect(calls[0]?.body).toEqual({ slot: "20:00", day: "2026-12-15" });
  });

  it("says when nothing is planned today", () => {
    show(<MedsTodayWidget body={{ ...body, lines: [] }} />);
    expect(screen.getByText("Heute ist keine Einnahme geplant.", { exact: false })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Zu den Medikamenten" }).getAttribute("href")).toBe("/medications/");
  });
});
