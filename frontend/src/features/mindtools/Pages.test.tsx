import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import { ActivitiesPage } from "./ActivitiesPage";
import type { ActivitiesData, Crisis, Kit, Skill } from "./api";
import { BreathePage } from "./BreathePage";
import { CrisisPage } from "./CrisisPage";
import { SkillsPage } from "./SkillsPage";

// Synthetic: a kit with one skill, one suggested from experience, an own skill outside the kit.
const cold: Skill = {
  key: "cold",
  name: "Kälte",
  text: "Kaltes Wasser über die Handgelenke.",
  caution: true,
  kit: true,
  seen: "3-mal genutzt · 2-mal deutlich geholfen · meist bei hoher Anspannung",
};
const walk: Skill = { key: "walk", name: "Schnell gehen", text: "", caution: false, kit: false, seen: "2-mal genutzt" };
const own: Skill = { key: "own-1", name: "Laute Musik", text: "", caution: false, kit: false, seen: "" };
const kit: Kit = {
  put_in: [walk],
  rarely: [],
  kit: [{ zone: "Hohe Anspannung (ab 70)", skills: [cold] }],
  all: [
    { zone: "Hohe Anspannung (ab 70)", skills: [cold, walk] },
    { zone: "Mittlere Anspannung", skills: [own] },
    { zone: "Niedrige Anspannung", skills: [] },
  ],
  zones: [
    { key: "high", label: "Hohe Anspannung" },
    { key: "mid", label: "Mittlere Anspannung" },
  ],
  caution: "Nur so, dass es nicht schadet.",
  any_seen: true,
  mid: 30,
  high: 70,
};
const crisis: Crisis = {
  sections: [
    { key: "signs", label: "Woran merke ich, dass eine Krise beginnt?", value: "Synthetic sign\nzweite Zeile" },
    { key: "self", label: "Was kann ich selbst tun?", value: "" },
  ],
  filled: true,
  unreadable: false,
  kit: [{ name: "Kälte", zone: "Hohe Anspannung", text: "Kaltes Wasser.", caution: true }],
  caution: "Nur so, dass es nicht schadet.",
  people: [{ name: "Synthetic Partner", organisation: "", phone: "0170 1" }],
};
const activities: ActivitiesData = {
  today: "2026-12-12",
  open: [
    {
      key: "act-00000000-0000-4000-8000-000000000001",
      title: "Synthetic walk",
      when: "Sa, 12.12. · Freude und Freizeit",
      day: "Sa, 12.12.",
      skipped: false,
      pleasure: null,
      mastery: null,
    },
  ],
  coming: [
    {
      key: "act-00000000-0000-4000-8000-000000000002",
      title: "Synthetic call",
      when: "So, 13.12.",
      day: "So, 13.12.",
      skipped: false,
      pleasure: null,
      mastery: null,
    },
  ],
  finished: [
    {
      key: "act-00000000-0000-4000-8000-000000000003",
      title: "Synthetic tea",
      when: "Fr, 11.12.",
      day: "Fr, 11.12.",
      skipped: true,
      pleasure: null,
      mastery: null,
    },
  ],
  areas: [{ key: "joy", label: "Freude und Freizeit" }],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let served: unknown = kit;
let fail = false;

function show(page: React.ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{page}</QueryClientProvider>);
}
const sent = () => calls.filter((call) => call.method !== "GET");
const last = (n: number) => sent()[n]?.url.split("/api/v1/mind/")[1];

beforeEach(() => {
  calls.length = 0;
  fail = false;
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const text = request.method === "GET" ? "" : await request.clone().text();
      calls.push({ method: request.method, url: request.url, body: text ? JSON.parse(text) : null });
      if (fail && request.method === "GET")
        return new Response("{}", { status: 500, headers: { "Content-Type": "application/json" } });
      const answer =
        request.method === "GET"
          ? served
          : { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] };
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the skills kit", () => {
  it("shows the kit, what experience says in the server's words, and the caution where it applies", async () => {
    served = kit;
    show(<SkillsPage />);
    const hints = within(
      (await screen.findByRole("heading", { level: 2, name: "Aus deiner Erfahrung" })).closest(
        "section",
      ) as HTMLElement,
    );
    expect(hints.getByText("hat dir schon mehrmals geholfen.", { exact: false })).toBeTruthy();
    const inKit = within(
      screen.getByRole("heading", { level: 2, name: "In deinem Koffer" }).closest("section") as HTMLElement,
    );
    expect(inKit.getByText("3-mal genutzt · 2-mal deutlich geholfen · meist bei hoher Anspannung")).toBeTruthy();
    expect(inKit.getByText("⚠ Nur so, dass es nicht schadet.")).toBeTruthy();
    expect(screen.getByText(/Sie ersetzen kein Skills-Training/)).toBeTruthy();
    expect(screen.getByText("(mittel ab 30, hoch ab 70)")).toBeTruthy();
    fireEvent.click(hints.getByRole("button", { name: "In den Koffer: Schnell gehen" }));
    fireEvent.click(inKit.getByRole("button", { name: "Aus dem Koffer nehmen: Kälte" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect([last(0), last(1)]).toEqual(["skills/walk/kit_in", "skills/cold/kit_out"]);
  });

  it("edits the list: an own skill, removing one, and the limits", async () => {
    served = kit;
    show(<SkillsPage />);
    await screen.findByRole("heading", { level: 2, name: "In deinem Koffer" });
    expect(screen.queryByRole("button", { name: "Aus der Liste entfernen: Laute Musik", hidden: true })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Liste bearbeiten" }));
    fireEvent.click(screen.getByRole("button", { name: "Aus der Liste entfernen: Laute Musik" }));
    await waitFor(() => expect(sent().length).toBe(1)); // one thing at a time: the buttons wait meanwhile
    await waitFor(() =>
      expect((screen.getByRole("button", { name: "Hinzufügen" }) as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.change(screen.getByLabelText("Skill"), { target: { value: "Synthetic own skill" } });
    fireEvent.change(screen.getByLabelText("Bereich der Anspannung"), { target: { value: "mid" } });
    fireEvent.click(screen.getByRole("button", { name: "Hinzufügen" }));
    await waitFor(() => expect(sent().length).toBe(2));
    await waitFor(() =>
      expect(
        (screen.getByRole("button", { name: "Grenzen speichern", hidden: true }) as HTMLButtonElement).disabled,
      ).toBe(false),
    );
    fireEvent.change(screen.getByLabelText("Mittlere Anspannung ab"), { target: { value: "40" } });
    fireEvent.click(screen.getByRole("button", { name: "Grenzen speichern", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(last(0)).toBe("skills/own-1/remove");
    expect(sent()[1]?.body).toEqual({ name: "Synthetic own skill", zone: "mid" });
    expect(last(2)).toBe("skills/limits");
    expect(sent()[2]?.body).toEqual({ mid: 40, high: 70 });
  });

  it("says so when the kit is empty and opens the list", async () => {
    served = { ...kit, put_in: [], kit: [], any_seen: false };
    setBoot({ formal: true });
    show(<SkillsPage />);
    expect(await screen.findByText(/Ihr Koffer ist noch leer/)).toBeTruthy();
    expect(document.querySelectorAll("details.skill-zone[open]").length).toBe(3);
    expect(screen.getByText("Für diesen Bereich noch keine Skills.")).toBeTruthy();
  });
});

describe("the breathing exercise", () => {
  it("never starts by itself and can be paused at any time", () => {
    show(<BreathePage />);
    const box = document.querySelector(".breath") as HTMLElement;
    expect(box.className).toBe("breath is-paused");
    const button = screen.getByRole("button", { name: "Starten" });
    fireEvent.click(button);
    expect(box.className).toBe("breath");
    expect(button.textContent).toBe("Anhalten");
    expect(button.getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(button);
    expect(box.className).toBe("breath is-paused");
    expect(button.textContent).toBe("Weiter");
  });
});

describe("the crisis plan", () => {
  it("shows the numbers first, the kit, the contacts and the plan as written", async () => {
    served = crisis;
    show(<CrisisPage />);
    expect(await screen.findByText("Synthetic sign", { exact: false })).toBeTruthy();
    expect(screen.getByRole("link", { name: "0800 111 0 111" }).getAttribute("href")).toBe("tel:08001110111");
    expect(screen.getByRole("link", { name: "112" }).getAttribute("href")).toBe("tel:112");
    expect(screen.getByRole("link", { name: "0170 1" }).getAttribute("href")).toBe("tel:01701");
    expect(screen.getByText("⚠ Nur so, dass es nicht schadet.")).toBeTruthy();
    expect(screen.getByText(/löst keinen Alarm aus/)).toBeTruthy();
    expect(screen.getByText("–")).toBeTruthy(); // a section left empty
    expect(screen.queryByLabelText(/Woran merke ich/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Ändern" }));
    fireEvent.change(screen.getByLabelText(/Was kann ich selbst tun/), { target: { value: "Synthetic step" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.body).toEqual({ sections: { signs: "Synthetic sign\nzweite Zeile", self: "Synthetic step" } });
    await waitFor(() => expect(screen.queryByLabelText(/Was kann ich selbst tun/)).toBeNull());
  });

  it("keeps the numbers to call when nothing else loads, and starts with the form when there is no plan", async () => {
    fail = true;
    const first = show(<CrisisPage />);
    expect(await screen.findByText("Die Seite konnte nicht geladen werden.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "116 117" })).toBeTruthy();
    first.unmount();
    fail = false;
    served = {
      ...crisis,
      filled: false,
      kit: null,
      people: [],
      sections: crisis.sections.map((section) => ({ ...section, value: "" })),
    };
    show(<CrisisPage />);
    expect(await screen.findByLabelText(/Woran merke ich/)).toBeTruthy();
    expect(screen.queryByRole("heading", { level: 2, name: "Mein Skillskoffer" })).toBeNull(); // the person does not use skills
  });
});

describe("the activities", () => {
  it("plans one, and notes how a due one went: done or not, both are fine", async () => {
    served = activities;
    show(<ActivitiesPage />);
    expect(await screen.findByText("Synthetic walk")).toBeTruthy();
    expect(screen.getByText("Sa, 12.12. · Freude und Freizeit")).toBeTruthy();
    expect(screen.getByText("(hat nicht geklappt)")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Aktivität"), { target: { value: "Synthetic tea" } });
    fireEvent.change(screen.getByLabelText("Lebensbereich"), { target: { value: "joy" } });
    fireEvent.click(screen.getByRole("button", { name: "Planen" }));
    fireEvent.change(screen.getByLabelText("Freude"), { target: { value: "8" } });
    fireEvent.click(screen.getByRole("button", { name: "Fertig" }));
    fireEvent.click(screen.getByRole("button", { name: "Hat nicht geklappt" }));
    await waitFor(() => expect(sent().length).toBe(3));
    expect(sent()[0]?.body).toEqual({ title: "Synthetic tea", day: "2026-12-12", area: "joy" });
    expect(last(1)).toBe(`activities/${activities.open[0]?.key}/done`);
    expect(sent()[1]?.body).toEqual({ pleasure: 8, mastery: 5 });
    expect(last(2)).toBe(`activities/${activities.open[0]?.key}/skipped`);
    expect(sent()[2]?.body).toEqual({ pleasure: null, mastery: null });
  });
});
