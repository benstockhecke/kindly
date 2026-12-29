import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import { EntryPage, TopicsPage } from "./Pages";

function show(page: ReactNode, answer: unknown, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () => new Response(JSON.stringify(answer), { status, headers: { "Content-Type": "application/json" } }),
    ),
  );
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{page}</QueryClientProvider>);
}
afterEach(() => vi.unstubAllGlobals());

const tile = (key: string, title: string, more: object = {}) => ({
  key,
  title,
  text: `${title}: was dort wartet`,
  icon: key,
  href: `/${key}/`,
  today: null,
  done: null,
  due: null,
  last: null,
  ...more,
});
const diary = tile("diary", "Wie es mir geht", { href: "/mind/diary/", icon: "smile" });
const pressure = tile("blood_pressure", "Blutdruck", { today: "07:40" });
const meds = tile("meds", "Medikament genommen", { today: "08:02", done: 2, due: 3 });
const apple = tile("upload:apple_health", "Apple Health", { last: "2026-12-03" });
const grouped = {
  grouped: true,
  recent: [pressure, diary],
  groups: [
    { key: "feel", title: "Wie es dir geht", tiles: [diary] },
    { key: "measure", title: "Messen", tiles: [pressure] },
    { key: "care", title: "Behandlung und Alltag", tiles: [meds] },
    { key: "upload", title: "Aus einem Gerät oder einer App", tiles: [apple] },
  ],
  modules: "/settings/modules/",
};

describe("+ Enter", () => {
  it("shows the groups under their headings, Recent on top, and links to the server's targets", async () => {
    show(<EntryPage />, grouped);
    expect(await screen.findByRole("heading", { level: 1, name: "Was möchtest du festhalten?" })).toBeTruthy();
    await screen.findByRole("heading", { level: 2, name: "Zuletzt" }); // once the data are there
    const headings = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(headings).toEqual([
      "Zuletzt",
      "Wie es dir geht",
      "Messen",
      "Behandlung und Alltag",
      "Aus einem Gerät oder einer App",
    ]);
    const links = screen.getAllByRole("link", { name: /^Wie es mir geht/ });
    expect(links.length).toBe(2); // in Recent and at its fixed place
    expect(links[0]?.getAttribute("href")).toBe("/mind/diary/");
    expect(links[0]?.querySelector("use")?.getAttribute("href")).toBe("/static/icons/sprite.svg#i-smile");
    expect(screen.getByText(/Exportiere die Datei in der App des Geräts/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Themen und Funktionen" }).getAttribute("href")).toBe("/settings/modules/");
    expect(document.title).toBe("Eintragen · kindly");
  });

  it("says today's status in the tile and in the link's name", async () => {
    show(<EntryPage />, grouped);
    const [blood] = await screen.findAllByRole("link", { name: /^Blutdruck/ });
    expect(blood?.getAttribute("aria-label")).toBe("Blutdruck, Blutdruck: was dort wartet, heute 07:40 eingetragen");
    expect(blood?.textContent).toContain("heute ✓ 07:40");
    const pills = screen.getByRole("link", { name: /^Medikament genommen/ });
    expect(pills.textContent).toContain("2 von 3"); // not all ticked off: no ✓
    expect(pills.getAttribute("aria-label")).toContain("heute 2 von 3 abgehakt");
    expect(screen.getByRole("link", { name: /^Apple Health/ }).textContent).toContain("zuletzt 3. Dez");
  });

  it("is one list without headings for few tiles, and says so when the page could not be loaded", async () => {
    setBoot({ formal: true });
    show(<EntryPage />, { grouped: false, recent: [], groups: grouped.groups.slice(0, 2), modules: "/m/" });
    expect(await screen.findByRole("link", { name: /^Blutdruck/ })).toBeTruthy();
    expect(screen.queryAllByRole("heading", { level: 2 })).toEqual([]);
    expect(screen.getByText("Fehlt etwas?")).toBeTruthy();
    show(<EntryPage />, {}, 500);
    expect((await screen.findByRole("alert")).textContent).toContain("konnte nicht geladen werden");
  });
});

describe("My topics", () => {
  it("shows the topics, or the way to choose one", async () => {
    const sleep = {
      title: "Schlaf",
      text: "Für alle, die besser schlafen wollen",
      icon: "moon",
      href: "/topics/sleep/",
    };
    const pain = { title: "Schmerz", text: "Bei Schmerzen, die bleiben", icon: "bandage", href: "/topics/pain/" };
    show(<TopicsPage />, { tiles: [sleep, pain], modules: "/m/" });
    expect((await screen.findAllByRole("link", { name: /Schlaf|Schmerz/ })).length).toBe(2);
    expect(screen.getByRole("link", { name: "Themen hinzufügen oder entfernen" })).toBeTruthy();
    show(<TopicsPage />, { tiles: [], modules: "/m/" });
    expect(await screen.findByText(/Hier ist noch nichts\. Wähle unter/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Themen wählen" }).getAttribute("href")).toBe("/m/");
  });
});
