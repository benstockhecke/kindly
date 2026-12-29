import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SorenessDay } from "./api";
import { CheckinWidget } from "./CheckinWidget";
import { QuickEntryWidget } from "./QuickEntryWidget";
import { SorenessWidget } from "./SorenessWidget";

function show(widget: ReactNode) {
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={queries}>{widget}</QueryClientProvider>);
}

interface Call {
  method: string;
  url: string;
  body: unknown;
}
const calls: Call[] = [];
let reply: (call: Call) => unknown = () => ({
  saved: true,
  said: [{ level: "success", text: "Gespeichert.", html: false }],
});

beforeEach(() => {
  calls.length = 0;
  reply = () => ({ saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const call = {
        method: request.method,
        url: request.url,
        body: request.method === "POST" ? await request.clone().json() : null,
      };
      calls.push(call);
      return new Response(JSON.stringify(reply(call)), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());
const posted = () => calls.filter((call) => call.method === "POST");

describe("the check-in", () => {
  const body = {
    kind: "checkin" as const,
    scales: [
      {
        key: "mood.mood",
        text: "Stimmung",
        low: "sehr gedrückt",
        high: "sehr gut",
        examples: { "70": "meist heiter" },
      },
    ],
    diary: "/mind/diary/",
    course: "none" as const,
    today: [],
    note: false,
  };

  it("starts without a value and sends nothing the person did not give", async () => {
    show(<CheckinWidget id="w7" body={body} />);
    const slider = screen.getByLabelText("Stimmung") as HTMLInputElement;
    expect(slider.className).toContain("is-unset");
    expect(slider.getAttribute("aria-valuetext")).toBe("noch nichts gewählt");
    expect(screen.getByText("Bewege den Regler: Hier erscheinen Beispiele zu jedem Schritt.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "keine Angabe" })).toBeNull();
    reply = () => ({ saved: false, said: [{ level: "error", text: "Bewege zuerst einen Regler.", html: false }] });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(posted().length).toBe(1));
    expect(posted()[0]?.body).toEqual({ ratings: {}, note: "" });
    expect((await screen.findByRole("alert")).textContent).toBe("Bewege zuerst einen Regler.");
  });

  it("sends a moved slider, shows the example of its step and what the server says", async () => {
    show(<CheckinWidget id="w7" body={body} />);
    const slider = screen.getByLabelText("Stimmung") as HTMLInputElement;
    fireEvent.change(slider, { target: { value: "70" } });
    expect(slider.className).not.toContain("is-unset");
    expect(slider.getAttribute("aria-valuetext")).toBe("70 / 100");
    expect(slider.style.getPropertyValue("--fill")).toBe("70%");
    expect(screen.getByText("meist heiter")).toBeTruthy();
    reply = () => ({
      saved: true,
      said: [
        { level: "success", text: "Gespeichert.", html: false },
        { level: "warning", text: 'Hilfe: <a href="tel:112">112</a>', html: true },
      ],
    });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
    expect(posted()[0]?.url).toContain("/api/v1/mind/moment");
    expect(posted()[0]?.body).toEqual({ ratings: { "mood.mood": 70 }, note: "" });
    expect(screen.getByRole("link", { name: "112" }).getAttribute("href")).toBe("tel:112"); // the server's safe HTML
    await waitFor(() => expect(slider.className).toContain("is-unset")); // ready for the next entry
  });

  it("sends a free text with the entry when the widget shows the field (request, 2026-12-21", async () => {
    show(<CheckinWidget id="w7" body={{ ...body, note: true }} />);
    const field = screen.getByLabelText("Notiz (bleibt verschlüsselt im Tagebuch)") as HTMLTextAreaElement;
    fireEvent.change(field, { target: { value: "Ein synthetischer Satz" } });
    reply = () => ({ saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }] });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(posted().length).toBe(1));
    expect(posted()[0]?.body).toEqual({ ratings: {}, note: "Ein synthetischer Satz" });
    await waitFor(() => expect(field.value).toBe("")); // ready for the next entry
  });

  it("empties at once on saving, as freshly loaded, and gives back what could not be saved (request, 2026-12-21", async () => {
    show(<CheckinWidget id="w7" body={{ ...body, note: true }} />);
    const slider = screen.getByLabelText("Stimmung") as HTMLInputElement;
    const field = screen.getByLabelText("Notiz (bleibt verschlüsselt im Tagebuch)") as HTMLTextAreaElement;
    fireEvent.change(slider, { target: { value: "35" } });
    fireEvent.change(field, { target: { value: "Ein synthetischer Satz" } });
    reply = () => ({ saved: false, said: [{ level: "error", text: "Die Zeit liegt in der Zukunft.", html: false }] });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect(slider.className).toContain("is-unset"); // at once, before the answer
    expect(field.value).toBe("");
    await waitFor(() => expect(field.value).toBe("Ein synthetischer Satz")); // not saved: back again
    expect(slider.value).toBe("35");
    expect(slider.className).not.toContain("is-unset");
  });

  it("has no free text field unless chosen", () => {
    show(<CheckinWidget id="w7" body={body} />);
    expect(screen.queryByLabelText("Notiz (bleibt verschlüsselt im Tagebuch)")).toBeNull();
  });

  it("takes a rating back with “not given”", () => {
    show(<CheckinWidget id="w7" body={body} />);
    fireEvent.change(screen.getByLabelText("Stimmung"), { target: { value: "30" } });
    fireEvent.click(screen.getByRole("button", { name: "keine Angabe" }));
    expect((screen.getByLabelText("Stimmung") as HTMLInputElement).className).toContain("is-unset");
  });
});

describe("the quick entry", () => {
  const base = {
    kind: "quick_entry" as const,
    labs: [],
    missing: [],
    profile: "/settings/personal/",
    today: "2026-12-11",
  };
  const weight = { code: "loinc:29463-7", name: "Körpergewicht", unit: "kg" };

  it("sends the numbers as typed; the server reads them", async () => {
    show(<QuickEntryWidget body={{ ...base, entry: "body", fields: [weight] }} />);
    fireEvent.change(screen.getByLabelText("Körpergewicht (kg)"), { target: { value: "81,4" } });
    fireEvent.change(screen.getByLabelText("Datum"), { target: { value: "2026-12-10" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
    expect(posted()[0]?.url).toContain("/api/v1/home/entry");
    expect(posted()[0]?.body).toEqual({ entry: "body", day: "2026-12-10", values: { "loinc:29463-7": "81,4" } });
    expect((screen.getByLabelText("Körpergewicht (kg)") as HTMLInputElement).value).toBe("");
    expect((screen.getByLabelText("Datum") as HTMLInputElement).max).toBe("2026-12-11");
  });

  it("keeps the input when the server refuses it and says why", async () => {
    reply = () => ({ saved: false, said: [{ level: "error", text: "Dieser Wert ist nicht plausibel.", html: false }] });
    show(<QuickEntryWidget body={{ ...base, entry: "body", fields: [weight] }} />);
    fireEvent.change(screen.getByLabelText("Körpergewicht (kg)"), { target: { value: "814" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect((await screen.findByRole("alert")).textContent).toBe("Dieser Wert ist nicht plausibel.");
    expect((screen.getByLabelText("Körpergewicht (kg)") as HTMLInputElement).value).toBe("814");
  });

  it("a laboratory value: the value to choose and its number", async () => {
    const labs = [{ code: "loinc:4548-4", name: "HbA1c", unit: "%" }];
    show(<QuickEntryWidget body={{ ...base, entry: "lab", fields: [], labs }} />);
    fireEvent.change(screen.getByLabelText("Laborwert"), { target: { value: "loinc:4548-4" } });
    fireEvent.change(screen.getByLabelText("Wert"), { target: { value: "5,6" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(posted().length).toBe(1));
    expect(posted()[0]?.body).toEqual({
      entry: "lab",
      day: "2026-12-11",
      concept: "loinc:4548-4",
      value: "5,6",
      values: {},
    });
  });

  it("says what the profile lacks for the body fat", () => {
    show(<QuickEntryWidget body={{ ...base, entry: "tape", fields: [], missing: ["deine Größe"] }} />);
    expect(screen.getByText(/fehlt in deinem Profil: deine Größe\./)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Profil" }).getAttribute("href")).toBe("/settings/personal/");
  });
});

describe("muscle soreness", () => {
  const map: SorenessDay = {
    day: "2026-12-11",
    is_today: true,
    previous: "2026-12-10",
    next: null,
    entered: null,
    muscles: [
      { key: "chest", name: "Brust", level: 0, trained: true },
      { key: "quads", name: "Oberschenkel vorn", level: 1, trained: false },
    ],
    levels: [
      { level: 0, name: "kein" },
      { level: 1, name: "leicht" },
      { level: 2, name: "deutlich" },
      { level: 3, name: "stark" },
    ],
    trained: true,
    figures: [
      {
        side: "front",
        label: "vorn",
        defs: "<defs></defs>",
        outline: '<path d="M0,0"/>',
        lines: '<path d="M1,1"/>',
        shapes: [
          { key: "chest", svg: '<path d="M2,2"/>' },
          { key: "quads", svg: '<path d="M3,3"/>' },
        ],
      },
    ],
  };

  it("steps a muscle through the levels by tap and by keyboard, the list follows", () => {
    show(<SorenessWidget body={{ kind: "soreness", map }} />);
    const chest = screen.getByRole("button", { name: "Brust: kein" });
    expect(chest.getAttribute("class")).toBe("bm-m bm-l0 bm-trained");
    expect(chest.querySelector("title")?.textContent).toBe("Brust");
    fireEvent.click(chest);
    expect(screen.getByRole("button", { name: "Brust: leicht" }).getAttribute("class")).toContain("bm-l1");
    fireEvent.keyDown(screen.getByRole("button", { name: "Brust: leicht" }), { key: "Enter" });
    expect((screen.getByLabelText("Brust") as HTMLSelectElement).value).toBe("2");
    fireEvent.change(screen.getByLabelText("Oberschenkel vorn"), { target: { value: "3" } });
    expect(screen.getByRole("button", { name: "Oberschenkel vorn: stark" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Oberschenkel vorn: stark" }));
    expect(screen.getByRole("button", { name: "Oberschenkel vorn: kein" })).toBeTruthy(); // after strong: none
    expect(screen.getByText("Für diesen Tag noch nichts eingetragen.")).toBeTruthy();
    expect(screen.getByText("gestern trainiert")).toBeTruthy();
  });

  it("saves the day's levels and then shows what the server has", async () => {
    reply = (call) =>
      call.method === "POST"
        ? { saved: true, said: [{ level: "success", text: "Muskelkater gespeichert.", html: false }] }
        : { ...map, entered: "2026-12-11T07:30:00Z", muscles: [{ ...map.muscles[0], level: 1 }, map.muscles[1]] };
    show(<SorenessWidget body={{ kind: "soreness", map }} />);
    fireEvent.click(screen.getByRole("button", { name: "Brust: kein" }));
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(posted().length).toBe(1));
    expect(posted()[0]?.url).toContain("/api/v1/health/soreness");
    expect(posted()[0]?.body).toEqual({ day: "2026-12-11", levels: { chest: 1, quads: 1 } });
    expect(await screen.findByText(/Eingetragen am 11\. Dezember, 08:30; du kannst es noch ändern\./)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Brust: leicht" })).toBeTruthy();
    expect(screen.getByText("Muskelkater gespeichert.")).toBeTruthy(); // still there after the map came anew
  });

  it("goes back a day without loading the page", async () => {
    reply = () => ({ ...map, day: "2026-12-10", is_today: false, previous: "2026-12-09", next: "2026-12-11" });
    show(<SorenessWidget body={{ kind: "soreness", map }} />);
    expect(screen.queryByRole("button", { name: "Nächster Tag" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Vorheriger Tag" }));
    expect(await screen.findByText("Donnerstag, 10. Dezember")).toBeTruthy();
    expect(calls[0]?.url).toContain("/api/v1/health/soreness/2026-12-10");
    expect(screen.getByRole("button", { name: "Nächster Tag" })).toBeTruthy();
  });
});

describe("acute complaints as a quick entry", () => {
  const page = {
    today: "2026-12-12",
    day: "2026-12-12",
    day_title: "",
    phase: null,
    groups: [
      { key: "nose_throat", label: "Nase und Hals", symptoms: [{ key: "runny", label: "Schnupfen" }] },
      { key: "general", label: "Allgemein", symptoms: [{ key: "fever", label: "Fieber oder Schüttelfrost" }] },
    ],
    levels: [
      { key: "0", label: "keiner" },
      { key: "1", label: "leicht" },
      { key: "2", label: "mittel" },
      { key: "3", label: "stark" },
    ],
    tests: [],
    entry: { symptoms: { fever: 1 }, tests: [] },
    suggested: [],
    temperatures: [],
    course: [],
    past: [],
    warnings: [],
  };

  it("makes a symptom stronger with each tap and saves symptoms and temperature", async () => {
    reply = (call) => (call.method === "GET" ? page : { saved: true, said: [] });
    show(
      <QuickEntryWidget
        body={
          {
            kind: "quick_entry",
            entry: "illness",
            title: "Akute Beschwerden",
            fields: [
              { code: "runny", name: "Schnupfen", unit: "" },
              { code: "fever", name: "Fieber", unit: "" },
              { code: "temperature", name: "Temperatur", unit: "°C" },
            ],
            missing: [],
            labs: [],
            today: "2026-12-12",
          } as never
        }
      />,
    );
    const runny = await screen.findByRole("button", { name: "Schnupfen: keiner" });
    expect(screen.getByRole("button", { name: "Fieber oder Schüttelfrost: leicht" })).toBeTruthy(); // today's entry
    fireEvent.click(runny);
    fireEvent.click(screen.getByRole("button", { name: "Schnupfen: leicht" }));
    expect(screen.getByRole("button", { name: "Schnupfen: mittel" })).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Temperatur (°C)"), { target: { value: "38,2" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() => expect(calls.filter((c) => c.method === "POST").length).toBe(2));
    const [symptoms, temperature] = calls.filter((c) => c.method === "POST");
    expect(symptoms?.url).toContain("/api/v1/illness/day");
    expect(symptoms?.body).toMatchObject({ symptoms: { fever: 1, runny: 2 } });
    expect(temperature?.body).toMatchObject({ temperature: "38,2" });
  });
});
