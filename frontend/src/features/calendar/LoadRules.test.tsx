import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import { LoadRules } from "./LoadRules";

type Rule = { start: string; why: string; by: "person" | "assistant" | "planner"; at: string };
let rules: Rule[] = [];
const posted: { add: string[]; remove: string[] }[] = [];

beforeEach(() => {
  setBoot({ formal: false });
  rules = [{ start: "Duschen", why: "Routine", by: "planner", at: "2026-12-20" }];
  posted.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      if (request.method === "POST") {
        const body = await request.clone().json();
        posted.push(body);
        rules = [
          ...rules.filter((r) => !body.remove.includes(r.start)),
          ...body.add.map((start: string) => ({ start, why: "", by: "person", at: "2026-12-20" })),
        ];
      }
      return new Response(JSON.stringify({ rules, most: 40 }), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("appointments that never count as load (request, 2026-12-20", () => {
  it("shows the list, adds several beginnings at once and takes one out", async () => {
    render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <LoadRules />
      </QueryClientProvider>,
    );
    const list = await screen.findByRole("list");
    expect(within(list).getByText("Duschen")).toBeTruthy();
    expect(within(list).getByText("(vom persönlichen Assistenten)")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Titelanfang hinzufügen (mehrere mit Komma)"), {
      target: { value: "Rasieren, Abendroutine" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Hinzufügen" }));
    await waitFor(() => expect(screen.getByText("Abendroutine")).toBeTruthy());
    expect(posted[0]).toEqual({ add: ["Rasieren", "Abendroutine"], remove: [] });
    fireEvent.click(screen.getByRole("button", { name: "„Duschen“ entfernen" }));
    await waitFor(() => expect(screen.queryByText("Duschen")).toBeNull());
    expect(posted[1]).toEqual({ add: [], remove: ["Duschen"] });
  });
});
