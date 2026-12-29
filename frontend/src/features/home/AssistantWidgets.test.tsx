import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AskControls, AssistantBoardWidget, AssistantChatWidget } from "./AssistantWidgets";
import type { BodyOf } from "./api";

function show(widget: ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{widget}</QueryClientProvider>);
}

const board: BodyOf<"assistant_board"> = {
  kind: "assistant_board",
  ready: true,
  proactive: true,
  id: "b1",
  blocks: [
    { type: "card", title: "Yoga ausfallen lassen", text: "Beispieltext.", cancel: [], removed: [] },
    {
      type: "card",
      title: "Training pausieren",
      text: "Eine Pause ist sinnvoll.",
      cancel: [{ ref: "aaaaaaaaaaaa", title: "Krafttraining", when: "Di 03.11. 18:00–19:00" }],
      removed: [],
    },
    {
      type: "card",
      title: "Kurs abmelden",
      text: "Beispieltext.",
      cancel: [],
      removed: [{ ref: "bbbbbbbbbbbb", title: "Kurs", when: "Di 03.11. 08:00–14:30" }],
    },
    { type: "link", label: "Zum Plan", href: "/plan/" },
    {
      type: "ask",
      index: 4,
      question: "Wie hast du geschlafen?",
      answer: "choice",
      options: ["Gut", "Schlecht"],
      unit: "",
      answered: "",
    },
  ],
  at: null,
  until: null,
  settings: "/assistant/",
};

describe("the assistant on the start page", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("answers a question with a tap: it goes as the person's message, tied to the question", async () => {
    const sent: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        sent.push(await request.clone().json());
        return new Response(JSON.stringify({ messages: [], error: "" }), {
          headers: { "Content-Type": "application/json" },
        });
      }),
    );
    show(<AssistantBoardWidget body={board} />);
    expect(screen.getByText("Yoga ausfallen lassen").tagName).toBe("STRONG");
    fireEvent.click(screen.getByRole("button", { name: "Schlecht" }));
    await waitFor(() => expect(sent).toEqual([{ text: "Schlecht", reply_to: "b1:4" }]));
    expect(screen.getByRole("link", { name: "Zum Plan" }).getAttribute("href")).toBe("/plan/");
    // a card that leaves out appointments offers to remove them, one already done says so (ADR-0182)
    expect(screen.getAllByRole("button", { name: "Aus dem Kalender entfernen" }).length).toBe(1);
    expect(screen.getByText("Erledigt: aus dem Kalender entfernt (Kurs)")).toBeTruthy();
  });

  it("asks a number in a field with its unit, and shows the answer once given", () => {
    const answer = vi.fn();
    const ask = { question: "Wie viele Stunden?", answer: "number" as const, options: [], unit: "h" };
    const { rerender } = render(<AskControls ask={ask} answered="" busy={false} onAnswer={answer} />);
    fireEvent.change(screen.getByLabelText("Wie viele Stunden?"), { target: { value: "7.5" } });
    fireEvent.click(screen.getByRole("button", { name: "Antworten" }));
    expect(answer).toHaveBeenCalledWith("7.5 h");
    rerender(<AskControls ask={ask} answered="7,5 h" busy={false} onAnswer={answer} />);
    expect(screen.getByText("✓ 7,5 h")).toBeTruthy();
  });

  it("the chat shows the conversation and sends what is typed", async () => {
    const sent: unknown[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        if (request.method === "POST") sent.push(await request.clone().json());
        const chat = {
          ready: true,
          settings: "/assistant/",
          messages: [
            {
              id: "m1",
              role: "assistant",
              kind: "",
              status: "done",
              text: "Wie geht es dir?",
              at: "08:00",
              error: "",
              ask: null,
              proposal: false,
              charts: [{ title: "Schlaf an Trainingstagen", chart: { type: "line" }, periods: [] }],
              actions: [],
              stopped: false,
            },
          ],
        };
        return new Response(JSON.stringify(request.method === "POST" ? { messages: [], error: "" } : chat), {
          headers: { "Content-Type": "application/json" },
        });
      }),
    );
    show(<AssistantChatWidget body={{ kind: "assistant_chat", ready: true, settings: "/assistant/" }} />);
    expect(await screen.findByText("Wie geht es dir?")).toBeTruthy();
    expect(screen.getByRole("figure", { name: "Schlaf an Trainingstagen" })).toBeTruthy(); // a chart kindly computed
    fireEvent.change(screen.getByLabelText("Frag den Assistenten …"), { target: { value: "Gut, danke" } });
    fireEvent.click(screen.getByRole("button", { name: "Senden" }));
    await waitFor(() => expect(sent).toEqual([{ text: "Gut, danke", reply_to: "" }]));
  });

  it("while an answer is written the person can stop it; what it did in the calendar shows", async () => {
    const posted: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (request: Request) => {
        if (request.method === "POST") posted.push(new URL(request.url).pathname);
        const message = (id: string, status: string, text: string, actions: string[]) => ({
          id,
          role: "assistant",
          kind: "",
          status,
          text,
          at: "08:00",
          error: "",
          ask: null,
          proposal: false,
          charts: [],
          actions,
          stopped: false,
        });
        const chat = {
          ready: true,
          settings: "/assistant/",
          messages: [
            message("m1", "done", "Erledigt.", ["Eingetragen: Spaziergang (18.12., 10:00–11:00) – kindly"]),
            message("m2", "running", "Ich schaue …", []),
          ],
        };
        return new Response(JSON.stringify(request.method === "POST" ? { stopped: 1 } : chat), {
          headers: { "Content-Type": "application/json" },
        });
      }),
    );
    show(<AssistantChatWidget body={{ kind: "assistant_chat", ready: true, settings: "/assistant/" }} />);
    expect(await screen.findByText("✓ Eingetragen: Spaziergang (18.12., 10:00–11:00) – kindly")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Senden" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Stopp" }));
    await waitFor(() => expect(posted).toEqual(["/api/v1/assistant/chat/stop"]));
  });

  it("without a key it points to the settings", () => {
    show(<AssistantBoardWidget body={{ ...board, ready: false }} />);
    expect(screen.getByRole("link", { name: "Einstellungen des Assistenten" })).toBeTruthy();
  });
});
