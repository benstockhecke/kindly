import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Talk, Talks } from "./api";
import { messageRoutes } from "./route";

// Synthetic: two conversations, one with an unread message, one whose sharing ended.
const help =
  '<p class="small muted not-urgent">Nicht für Notfälle: Eine Antwort kann Tage dauern. <a href="tel:112">112</a></p>';
const talks: Talks = {
  help,
  talks: [
    {
      id: 4,
      name: "Dr. Anna Synthetic",
      initials: "AS",
      unread: 1,
      last: "12.12.2026 09:30 · Wie war die Woche?",
      state: "open",
    },
    { id: 5, name: "Jemand", initials: "?", unread: 0, last: "", state: "ended" },
  ],
};
const talk: Talk = {
  id: 4,
  name: "Dr. Anna Synthetic",
  who_note: "Ärztin · Praxis am Park",
  items: [
    { id: 1, mine: true, at: "11.12.2026 18:00", text: "Guten Abend,\nkurze Frage.", read: true },
    { id: 2, mine: false, at: "12.12.2026 09:30", text: "Wie war die Woche?", read: false },
  ],
  state: "open",
  most: 4000,
  help,
};
const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Talk = talk;
let answer = { saved: true, said: [] as { level: string; text: string; html: boolean }[] };

function show(path: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren(messageRoutes(root)),
    history: createMemoryHistory({ initialEntries: [path] }),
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
  shown = talk;
  answer = { saved: true, said: [] };
  setBoot({ formal: false, brand: "kindly", frame: "messages" });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      const path = new URL(request.url).pathname;
      calls.push({ method: request.method, url: path, body: text ? JSON.parse(text) : null });
      const found = request.method !== "GET" ? answer : path.endsWith("/messages") ? talks : shown;
      return new Response(JSON.stringify(found), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the person's messages", () => {
  it("list the conversations, say what is unread and what is closed, and that this is no way for emergencies", async () => {
    const router = show("/sharing/messages/");
    expect(await screen.findByText("Dr. Anna Synthetic")).toBeTruthy();
    expect(screen.getByRole("link", { name: "112" }).getAttribute("href")).toBe("tel:112"); // the server's own line
    expect(screen.getByText("Freigabe beendet, nur lesen")).toBeTruthy();
    expect(screen.getByText("Noch keine Nachrichten.")).toBeTruthy();
    expect(screen.getByTitle("ungelesen").textContent).toBe("1");
    fireEvent.click(screen.getByText("Dr. Anna Synthetic"));
    await waitFor(() => expect(router.state.location.pathname).toBe("/sharing/messages/4/"));
    expect(await screen.findByText("Ärztin · Praxis am Park")).toBeTruthy();
  });

  it("show a conversation, send a message and keep the text when it is refused", async () => {
    show("/sharing/messages/4/");
    expect(await screen.findByText(/Du · 11.12.2026 18:00 · gelesen/)).toBeTruthy();
    expect(screen.getByText(/Guten Abend,/).style.whiteSpace).toBe("pre-line"); // line breaks as written
    answer = {
      saved: false,
      said: [{ level: "error", text: "Viele Nachrichten in einer Stunde; bitte warte ein wenig.", html: false }],
    };
    fireEvent.change(screen.getByLabelText("Nachricht"), { target: { value: "Danke, gut." } });
    fireEvent.click(screen.getByRole("button", { name: "Senden" }));
    expect(await screen.findByText(/bitte warte ein wenig/)).toBeTruthy();
    expect((screen.getByLabelText("Nachricht") as HTMLTextAreaElement).value).toBe("Danke, gut.");
    answer = { saved: true, said: [] };
    fireEvent.click(screen.getByRole("button", { name: "Senden" }));
    await waitFor(() => expect((screen.getByLabelText("Nachricht") as HTMLTextAreaElement).value).toBe(""));
    expect(sent().map((call) => call.body)).toEqual([{ text: "Danke, gut." }, { text: "Danke, gut." }]);
  });

  it("lets the person close the conversation and open it again; an ended sharing can only be read", async () => {
    show("/sharing/messages/4/");
    fireEvent.click(await screen.findByRole("button", { name: "Nachrichten für diese Freigabe ausschalten" }));
    await waitFor(() =>
      expect(sent()[0]).toMatchObject({ method: "PUT", url: "/api/v1/sharing/messages/4/switch", body: { off: true } }),
    );
    shown = { ...talk, state: "off" };
    fireEvent.click(screen.getByRole("button", { name: "Nachrichten für diese Freigabe ausschalten" }));
    expect(await screen.findByText("Du hast Nachrichten für diese Freigabe ausgeschaltet.")).toBeTruthy();
    expect(screen.queryByLabelText("Nachricht")).toBeNull();
    expect(screen.getByRole("button", { name: "Nachrichten wieder erlauben" })).toBeTruthy();
  });

  it("an ended sharing: the conversation stays to read, nothing to write or switch", async () => {
    shown = { ...talk, state: "ended" };
    show("/sharing/messages/4/");
    expect(await screen.findByText(/lässt sich lesen, aber nicht fortsetzen/)).toBeTruthy();
    expect(screen.queryByLabelText("Nachricht")).toBeNull();
    expect(screen.queryByRole("button", { name: /Nachrichten/ })).toBeNull();
  });
});
