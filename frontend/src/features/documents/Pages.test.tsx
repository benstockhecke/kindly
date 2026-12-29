import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createMemoryHistory, createRootRoute, createRouter, Outlet, RouterProvider } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { setBoot } from "../../app/boot";
import type { Doc, DocsData } from "./api";
import { documentRoute, documentsRoute, readSearch } from "./route";

// Synthetic: a laboratory report with values found, a letter without a date, and the report's detail.
const UID = "00000000-0000-4000-8000-000000000001";
const categories = [
  { key: "lab", label: "Laborbefund", count: 1 },
  { key: "letter", label: "Arztbrief", count: 1 },
  { key: "other", label: "Sonstiges", count: 0 },
];
const list: DocsData = {
  documents: [
    {
      uid: UID,
      title: "Blutbild März",
      dated: "03.03.2026",
      uploaded: "04.03.2026",
      category: "Laborbefund",
      sender: "Synthetic Labor",
      values_found: true,
    },
    {
      uid: "00000000-0000-4000-8000-000000000002",
      title: "Arztbrief, 01.12.2026",
      dated: "",
      uploaded: "01.12.2026",
      category: "Arztbrief",
      sender: "",
      values_found: false,
    },
  ],
  categories,
  chosen: "",
  contacts: [{ id: 7, name: "Synthetic Labor" }],
  today: "2026-12-11",
};
const doc: Doc = {
  uid: UID,
  title: "Blutbild März",
  meta: "Laborbefund · 3. März 2026 · Synthetic Labor · 120,5 KB",
  image: false,
  file: `/documents/${UID}/file/`,
  category: "lab",
  issued_on: "2026-03-03",
  contact: 7,
  note: "Synthetic note",
  categories,
  contacts: [{ id: 7, name: "Synthetic Labor" }],
  status: "found",
  scanned: true,
  skipped: "Eine Zeile wurde nicht erkannt: Synthetic X. Du kannst sie von Hand eintragen.",
  taken: "",
  sampled: "2026-03-02",
  found: [
    {
      index: 0,
      name: "Cholesterin",
      line: "Cholesterin 212 mg/dl (< 200)",
      value: "212",
      unit: "mg/dL",
      units: [
        { key: "mg/dL", label: "mg/dl" },
        { key: "mmol/L", label: "mmol/l" },
      ],
      unit_ok: true,
      low: "",
      high: "200",
      taken: false,
      checked: true,
      earlier: [
        { text: "alter Vergleichswert 198 vom 01.09.2025: wird übernommen", state: "new", choosable: true },
        {
          text: "alter Vergleichswert 205 vom 01.03.2025: kindly hat 190 für diesen Tag; bleibt, wie es ist",
          state: "differs",
          choosable: false,
        },
      ],
    },
    {
      index: 2,
      name: "Ferritin",
      line: "Ferritin 4o",
      value: "",
      unit: "",
      units: [{ key: "ug/L", label: "µg/l" }],
      unit_ok: false,
      low: "",
      high: "",
      taken: false,
      checked: false,
      earlier: [],
    },
  ],
};

const calls: { method: string; url: string; body: unknown }[] = [];
let shown: Doc = doc;
let answer: unknown = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }], uid: UID };

function page(at: string) {
  const root = createRootRoute({ component: Outlet });
  const router = createRouter({
    routeTree: root.addChildren([documentsRoute(root), documentRoute(root)]),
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
  shown = doc;
  answer = { saved: true, said: [{ level: "success", text: "Gespeichert.", html: false }], uid: UID };
  setBoot({ formal: false });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      let body: unknown = null;
      if (request.method !== "GET" && (request.headers.get("Content-Type") ?? "").includes("multipart")) {
        const form = await request.clone().formData();
        body = Object.fromEntries(
          [...form.entries()].map(([key, value]) => [key, typeof value === "string" ? value : `file:${value.size}`]),
        );
      } else if (request.method !== "GET" && request.method !== "DELETE") {
        const text = await request.clone().text();
        body = text ? JSON.parse(text) : null;
      }
      calls.push({ method: request.method, url: request.url, body });
      const path = new URL(request.url).pathname;
      return new Response(
        JSON.stringify(request.method !== "GET" ? answer : path.endsWith("/documents") ? list : shown),
        { headers: { "Content-Type": "application/json" } },
      );
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("the documents", () => {
  it("reads the address strictly", () => {
    expect(readSearch({ category: "lab" })).toEqual({ category: "lab" });
    expect(readSearch({ category: "<x>" })).toEqual({});
  });

  it("lists them by kind", async () => {
    page("/documents/?category=lab");
    expect(await screen.findByRole("link", { name: "Blutbild März" })).toBeTruthy();
    expect(new URL(calls[0]?.url ?? "").search).toBe("?category=lab");
    expect(screen.getByRole("link", { name: "Blutbild März" }).getAttribute("href")).toBe(`/documents/${UID}/`);
    expect(screen.getByText("Werte gefunden")).toBeTruthy();
    expect(screen.getByText("hochgeladen am 01.12.2026")).toBeTruthy(); // no date of its own
    const kinds = within(screen.getByRole("navigation", { name: "Arten von Dokumenten" }));
    expect(kinds.getByRole("link", { name: "Laborbefund 1" }).getAttribute("href")).toBe("/documents/?category=lab");
    expect(kinds.queryByRole("link", { name: /Sonstiges/ })).toBeNull(); // none of that kind
    expect(kinds.getByRole("link", { name: "Alle" }).getAttribute("aria-current")).toBe("page");
  });

  it("uploads the file as a form without its name and opens the document", async () => {
    const router = page("/documents/");
    const field = await screen.findByLabelText("Datei");
    fireEvent.change(field, {
      target: { files: [new File(["synthetic"], "Arztbrief_Nachname_Vorname.pdf", { type: "application/pdf" })] },
    });
    fireEvent.change(screen.getByLabelText("Art"), { target: { value: "letter" } });
    fireEvent.change(screen.getByLabelText("Absender (Praxis, Labor)"), { target: { value: "7" } });
    fireEvent.submit(document.querySelector("form.document-upload") as HTMLFormElement); // the test environment does not see the chosen file as "filled in"
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toMatch(/\/api\/v1\/documents$/);
    expect(sent()[0]?.body).toEqual({
      file: "file:9",
      title: "",
      category: "letter",
      issued_on: "",
      contact: "7",
      note: "",
    });
    expect(JSON.stringify(calls)).not.toContain("Nachname");
    await waitFor(() => expect(router.state.location.pathname).toBe(`/documents/${UID}/`));
  });

  it("says what the server said when the file is refused", async () => {
    answer = {
      saved: false,
      said: [{ level: "error", text: "Bitte eine PDF-, JPEG- oder PNG-Datei hochladen.", html: false }],
      uid: null,
    };
    const router = page("/documents/");
    fireEvent.change(await screen.findByLabelText("Datei"), { target: { files: [new File(["x"], "x.txt")] } });
    fireEvent.submit(document.querySelector("form.document-upload") as HTMLFormElement); // the test environment does not see the chosen file as "filled in"
    expect(await screen.findByText("Bitte eine PDF-, JPEG- oder PNG-Datei hochladen.")).toBeTruthy();
    expect(router.state.location.pathname).toBe("/documents/");
  });

  it("offers the values read in a report with their lines, and takes over what is ticked", async () => {
    page(`/documents/${UID}/`);
    expect(await screen.findByRole("heading", { level: 1, name: "Blutbild März" })).toBeTruthy();
    expect(screen.getByText("PDF")).toBeTruthy(); // a PDF is never shown inside the page
    expect(screen.getByRole("link", { name: "Öffnen (herunterladen)" }).getAttribute("href")).toBe(
      `${doc.file}?download=1`,
    );
    expect(screen.getByText(/Aus einem Scan oder Foto gelesen/)).toBeTruthy();
    expect(screen.getByText("Cholesterin 212 mg/dl (< 200)")).toBeTruthy();
    expect(screen.getByText(/Eine Zeile wurde nicht erkannt/)).toBeTruthy();
    expect(screen.getByText("Einheit nicht erkannt: bitte wählen")).toBeTruthy();
    expect(screen.getByText(/kindly hat 190 für diesen Tag/).tagName).toBe("SPAN"); // shown, not to choose
    expect((screen.getByLabelText("Ferritin") as HTMLInputElement).checked).toBe(false);
    fireEvent.change(screen.getByLabelText("Wert: Cholesterin"), { target: { value: "5,5" } });
    fireEvent.change(screen.getByLabelText("Einheit: Cholesterin"), { target: { value: "mmol/L" } });
    fireEvent.click(screen.getByLabelText(/alter Vergleichswert 198/));
    fireEvent.click(screen.getByRole("button", { name: "Gewählte Werte übernehmen" }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.url).toContain(`/api/v1/documents/${UID}/take`);
    expect(sent()[0]?.body).toEqual({
      sampled_on: "2026-03-02",
      rows: [
        { index: 0, take: true, value: "5,5", unit: "mmol/L", low: "", high: "200", earlier: [false, false] },
        { index: 2, take: false, value: "", unit: "ug/L", low: "", high: "", earlier: [] },
      ],
    });
    expect(await screen.findByText("Gespeichert.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Dokument neu einlesen" }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.url).toContain(`/api/v1/documents/${UID}/read`);
  });

  it("changes and deletes a document, and shows a picture from the server's address", async () => {
    shown = { ...doc, image: true, status: "pending", found: [], skipped: "" };
    setBoot({ formal: true });
    const router = page(`/documents/${UID}/`);
    expect(await screen.findByText(/kindly liest die Werte dieses Befunds/)).toBeTruthy();
    expect(screen.getByRole("img", { name: "Blutbild März" }).getAttribute("src")).toBe(doc.file);
    expect(screen.getByRole("link", { name: "← Dokumente" }).getAttribute("aria-current")).toBeNull();
    fireEvent.change(screen.getByLabelText("Titel"), { target: { value: "Blutbild" } });
    fireEvent.change(screen.getByLabelText("Notiz (nur für Sie)"), { target: { value: "" } });
    fireEvent.click(screen.getByRole("button", { name: "Speichern", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(1));
    expect(sent()[0]?.method).toBe("PUT");
    expect(sent()[0]?.body).toEqual({
      title: "Blutbild",
      category: "lab",
      issued_on: "2026-03-03",
      contact: "7",
      note: "",
    });
    fireEvent.click(screen.getByRole("button", { name: "Dokument löschen", hidden: true }));
    await waitFor(() => expect(sent().length).toBe(2));
    expect(sent()[1]?.method).toBe("DELETE");
    await waitFor(() => expect(router.state.location.pathname).toBe("/documents/"));
  });
});
