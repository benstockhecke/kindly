import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { OwnEntries } from "./api";
import { OwnPage } from "./OwnPage";

const found: OwnEntries = {
  sections: [
    {
      area: "body",
      name: "Körper",
      summary: "Körpergewicht, Taille",
      fields: [],
      groups: [
        { legend: "Waage", key: "scales", fields: [{ code: "loinc:29463-7", label: "Körpergewicht (kg)" }] },
        { legend: "Maßband", key: "tape", fields: [{ code: "kindly:body.waist", label: "Taille (cm)" }] },
        { legend: "Messzange", key: "caliper", fields: [{ code: "kindly:skinfold.chest", label: "Brust (mm)" }] },
      ],
      missing_tape: ["deine Körpergröße"],
      missing_caliper: [],
    },
    {
      area: "vitals",
      name: "Vitalwerte",
      summary: "Ruhepuls, Blutdruck",
      fields: [{ code: "loinc:40443-4", label: "Ruhepuls (/min)" }],
      groups: [],
      missing_tape: [],
      missing_caliper: [],
    },
  ],
  rows: [{ id: 8, at: "2026-12-10T07:00:00Z", items: ["Körpergewicht: 81,4 kg", "Körperfett (Navy): 19,8 %"] }],
  today: "2026-12-11",
  lab: "/values/lab/",
  profile: "/settings/personal/",
};

const calls: { method: string; url: string; body: unknown }[] = [];
let outcome: unknown = {
  saved: true,
  said: [{ level: "success", text: "Gespeichert. Berechnet: Körperfett 19,8 %.", html: false }],
  errors: {},
};

function show(search = "") {
  window.history.replaceState(null, "", `/values/own/${search}`);
  const queries = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queries}>
      <OwnPage />
    </QueryClientProvider>,
  );
}
const area = (name: string) => within(screen.getByText(name).closest("details") as HTMLElement);

beforeEach(() => {
  calls.length = 0;
  outcome = {
    saved: true,
    said: [{ level: "success", text: "Gespeichert. Berechnet: Körperfett 19,8 %.", html: false }],
    errors: {},
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const body = request.method === "POST" ? await request.clone().json() : null;
      calls.push({ method: request.method, url: request.url, body });
      const answer = request.method === "GET" ? found : outcome;
      return new Response(JSON.stringify(answer), { headers: { "Content-Type": "application/json" } });
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("manual entries", () => {
  it("shows an area per section, the body in groups, and opens the one a link asks for", async () => {
    show("?open=vitals");
    expect(await screen.findByText("Körper")).toBeTruthy();
    expect((document.getElementById("area-vitals") as HTMLDetailsElement).open).toBe(true);
    expect((document.getElementById("area-body") as HTMLDetailsElement).open).toBe(false);
    expect(area("Körper").getByRole("group", { name: "Waage", hidden: true })).toBeTruthy();
    expect(area("Körper").getByText(/fehlt in deinem Profil: deine Körpergröße\./)).toBeTruthy();
    expect(area("Körper").getByText(/Aus den drei Hautfalten berechnet kindly/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Zu den Laborwerten", hidden: true }).getAttribute("href")).toBe(
      "/values/lab/",
    );
    expect(screen.getByText("Körpergewicht: 81,4 kg · Körperfett (Navy): 19,8 %")).toBeTruthy();
    expect(screen.getByText("10.12.2026 08:00")).toBeTruthy(); // Berlin
  });

  it("sends the numbers as typed with day and time, shows what the server says and empties the fields", async () => {
    show("?open=vitals");
    await screen.findByText("Vitalwerte");
    const vitals = area("Vitalwerte");
    fireEvent.change(await vitals.findByLabelText("Ruhepuls (/min)"), { target: { value: "57" } });
    fireEvent.change(vitals.getByLabelText("Datum"), { target: { value: "2026-12-10" } });
    fireEvent.change(vitals.getByLabelText("Uhrzeit (optional)"), { target: { value: "08:00" } });
    fireEvent.click(vitals.getByRole("button", { name: "Speichern" }));
    expect(await vitals.findByText(/Gespeichert\. Berechnet/)).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.url).toContain("/api/v1/health/own");
    expect(post?.body).toEqual({ area: "vitals", day: "2026-12-10", time: "08:00", values: { "loinc:40443-4": "57" } });
    await waitFor(() => expect((vitals.getByLabelText("Ruhepuls (/min)") as HTMLInputElement).value).toBe(""));
    expect(calls.filter((call) => call.method === "GET").length).toBe(2); // the last entries are asked again
  });

  it("puts what is wrong under its field and keeps the input", async () => {
    setBoot({ formal: true });
    outcome = {
      saved: false,
      said: [],
      errors: {
        "loinc:40443-4": ["Dieser Wert liegt außerhalb dessen, was für Ruhepuls plausibel ist."],
        "": ["Bitte mindestens einen Wert eintragen."],
      },
    };
    show("?open=vitals");
    await screen.findByText("Vitalwerte");
    const vitals = area("Vitalwerte");
    const field = (await vitals.findByLabelText("Ruhepuls (/min)")) as HTMLInputElement;
    fireEvent.change(field, { target: { value: "570" } });
    fireEvent.click(vitals.getByRole("button", { name: "Speichern" }));
    expect((await vitals.findAllByRole("alert")).map((a) => a.textContent)).toEqual([
      "Bitte mindestens einen Wert eintragen.",
      "Dieser Wert liegt außerhalb dessen, was für Ruhepuls plausibel ist.",
    ]);
    expect(field.value).toBe("570");
    expect(field.getAttribute("aria-invalid")).toBe("true");
    expect(screen.getByText("Ihre letzten Eingaben")).toBeTruthy();
  });

  it("deletes one of the last entries", async () => {
    outcome = { saved: true, said: [{ level: "success", text: "Der Eintrag ist gelöscht.", html: false }] };
    show();
    fireEvent.click(await screen.findByRole("button", { name: "Eintrag vom 10.12.2026 08:00 löschen", hidden: true }));
    await waitFor(() => expect(calls.some((call) => call.method === "DELETE")).toBe(true));
    expect(calls.find((call) => call.method === "DELETE")?.url).toContain("/api/v1/health/own/8");
    expect(await screen.findByText("Der Eintrag ist gelöscht.")).toBeTruthy();
  });
});
