// The interactive introduction (src/static/js/tour.js, modules/tour.py; ADR-0193) is plain script of the site,
// shared by the app's shell and the administration. Here it runs against a small page: the steps in order,
// optional ones without a target left out, the keys, and the one thing it sends.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const SCRIPT = readFileSync(resolve(__dirname, "../../src/static/js/tour.js"), "utf8");
const LABELS = {
  next: "Weiter",
  back: "Zurück",
  skip: "Einführung beenden",
  finish: "Fertig",
  understood: "Verstanden",
  count: "Schritt {n} von {m}",
};

function page(steps: object[], anchor = "nav a") {
  document.body.innerHTML = `
    <nav><a href="/" id="home">Heute</a><a href="/enter/" id="enter">Eintragen</a></nav>
    <button id="before">vorher</button>
    <div id="tour" hidden data-csrf="token-1" data-done="/tour/done/"></div>
    <script id="tour-steps" type="application/json">${JSON.stringify({ steps, labels: LABELS, anchor })}</script>`;
}
const STEPS = [
  { title: "Willkommen", text: "Kurz erklärt." },
  { title: "Heute", text: "Die Startseite.", targets: ['nav a[href="/"]'] },
  { title: "Fehlt", text: "Gibt es hier nicht.", targets: ["#nowhere"], optional: true },
  { title: "Eintragen", text: "Selbst eintragen.", targets: ["#nowhere", 'nav a[href="/enter/"]'] },
  { title: "Wiederfinden", text: "Im Menü am Namen.", targets: ["#before"] },
];

function run() {
  new Function(SCRIPT)();
  vi.advanceTimersByTime(700);
}
const card = () => document.querySelector<HTMLElement>(".tour-card");
const title = () => document.getElementById("tour-title")?.textContent;
const press = (key: string) =>
  document.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true }));
const button = (label: string) =>
  Array.from(document.querySelectorAll<HTMLButtonElement>(".tour-card button")).find((b) => b.textContent === label);

describe("the interactive introduction", () => {
  let sent: [string, RequestInit][];
  beforeEach(() => {
    vi.useFakeTimers();
    sent = [];
    vi.stubGlobal("fetch", (url: string, init: RequestInit) => {
      sent.push([url, init]);
      return Promise.resolve(new Response(null, { status: 204 }));
    });
    // jsdom lays nothing out: what is in the document counts as visible
    Element.prototype.getClientRects = function () {
      return (document.contains(this) ? [{}] : []) as unknown as DOMRectList;
    };
    Element.prototype.scrollIntoView = () => {};
    Object.defineProperty(document, "readyState", { value: "complete", configurable: true });
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    document.body.innerHTML = "";
  });

  it("goes through the steps, leaves out an optional one without a target, and notes the end once", () => {
    page(STEPS);
    document.getElementById("before")?.focus();
    run();
    expect(card()?.getAttribute("role")).toBe("dialog");
    expect(card()?.getAttribute("aria-modal")).toBe("true");
    expect(title()).toBe("Willkommen");
    expect(document.querySelector(".tour-count")?.textContent).toBe("Schritt 1 von 4");
    expect(document.activeElement?.id).toBe("tour-title");
    expect(button("Zurück")?.hidden).toBe(true);
    expect(document.querySelector<HTMLElement>(".tour-ring")?.hidden).toBe(true);

    button("Weiter")?.click();
    expect(title()).toBe("Heute");
    expect(document.querySelector<HTMLElement>(".tour-ring")?.hidden).toBe(false);
    button("Weiter")?.click();
    expect(title()).toBe("Eintragen"); // "Fehlt" has no target and is optional
    expect(document.querySelector(".tour-count")?.textContent).toBe("Schritt 3 von 4");
    button("Zurück")?.click();
    expect(title()).toBe("Heute");
    press("ArrowRight");
    press("ArrowRight");
    expect(title()).toBe("Wiederfinden"); // the last step: where the tour is found again
    expect(button("Fertig")).toBeTruthy();
    expect(button("Einführung beenden")?.hidden).toBe(true); // ending and finishing are the same here
    expect(sent).toEqual([]);

    button("Fertig")?.click();
    expect(card()).toBeNull();
    expect(document.querySelector(".tour-shade, .tour-ring")).toBeNull();
    expect(sent.length).toBe(1);
    expect(sent[0]?.[0]).toBe("/tour/done/");
    expect(sent[0]?.[1].method).toBe("POST");
    expect(sent[0]?.[1].headers).toEqual({ "X-CSRFToken": "token-1" });
    expect(sent[0]?.[1].body).toBeUndefined(); // nothing but "seen"
    expect(document.activeElement?.id).toBe("before"); // the focus goes back where it was
  });

  it("keeps the focus inside while open", () => {
    page(STEPS);
    run();
    press("Tab");
    expect(document.activeElement?.textContent).toBe("Einführung beenden");
    press("Tab");
    expect(document.activeElement?.textContent).toBe("Weiter"); // "Zurück" is hidden on the first step
    press("Tab");
    expect(document.activeElement?.textContent).toBe("Einführung beenden");
    press("Escape");
    press("Tab");
    expect(document.activeElement?.textContent).toBe("Verstanden"); // the only button that is left
    press("Escape"); // closed, so that its keys do not reach the next test
    expect(card()).toBeNull();
  });

  it.each([
    ["Escape", () => press("Escape")],
    ["the button", () => button("Einführung beenden")?.click()],
  ])("ended early with %s, it first says where to find it again", (_how, leave) => {
    page(STEPS);
    run();
    button("Weiter")?.click();
    leave();
    // noted at once, so it does not come back by itself even if the page is left now
    expect(sent.length).toBe(1);
    expect(title()).toBe("Wiederfinden");
    expect(document.querySelector<HTMLElement>(".tour-ring")?.hidden).toBe(false);
    expect(document.querySelector<HTMLElement>(".tour-count")?.hidden).toBe(true);
    expect(button("Zurück")?.hidden).toBe(true);
    expect(button("Einführung beenden")?.hidden).toBe(true);
    press("ArrowLeft");
    expect(title()).toBe("Wiederfinden"); // no way back into the tour that was ended
    button("Verstanden")?.click();
    expect(card()).toBeNull();
    expect(sent.length).toBe(1); // and not noted twice
  });

  it("ended on the last step, it just closes", () => {
    page(STEPS);
    run();
    for (let i = 0; i < 3; i++) press("ArrowRight");
    expect(title()).toBe("Wiederfinden");
    press("Escape");
    expect(card()).toBeNull();
    expect(sent.length).toBe(1);
  });

  it("puts the texts in as text, never as markup", () => {
    page([{ title: "<img src=x>", text: "<b>fett</b>" }]);
    run();
    expect(card()?.querySelector("img, b")).toBeNull();
    expect(title()).toBe("<img src=x>");
  });

  it("waits when the menu is not on the page", () => {
    page(STEPS, "#admin-nav");
    run();
    expect(card()).toBeNull();
    expect(sent).toEqual([]);
  });
});
