// The rules of the app's architecture as tests (ADR-0162, section 4): a failing test says what to do, so nobody
// has to remember the rule.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative, sep } from "node:path";
import { describe, expect, it } from "vitest";
import routes from "../../shared/routes.json";
import { INFORMAL, type Messages } from "../src/app/i18n";
import { appPaths } from "../src/app/router";

const SRC = join(__dirname, "..", "src");
const MAX_LINES = 400;

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}
const sources = files(SRC).filter((path) => /\.(ts|tsx|css)$/.test(path) && !path.endsWith("schema.d.ts"));
const code = sources.filter((path) => /\.(ts|tsx)$/.test(path));
const features = readdirSync(join(SRC, "features"));

describe("small contexts", () => {
  it(`no file of the app has more than ${MAX_LINES} lines: split it`, () => {
    const long = sources.filter((path) => readFileSync(path, "utf8").split("\n").length > MAX_LINES);
    expect(long.map((path) => relative(SRC, path))).toEqual([]);
  });

  it("a feature imports only itself, ui/, api/ and app/, never another feature", () => {
    const wrong: string[] = [];
    for (const path of code) {
      const parts = relative(SRC, path).split(sep);
      if (parts[0] !== "features") continue;
      for (const match of readFileSync(path, "utf8").matchAll(/from "(\.\.?\/[^"]+)"/g)) {
        const target = relative(SRC, join(path, "..", match[1] as string)).split(sep);
        if (target[0] === "features" && target[1] !== parts[1]) wrong.push(`${parts.join("/")} -> ${target.join("/")}`);
      }
    }
    expect(wrong).toEqual([]);
  });

  it("ui/ and api/ do not import features", () => {
    const wrong = code.filter((path) => {
      const top = relative(SRC, path).split(sep)[0];
      return (top === "ui" || top === "api") && /from "[^"]*features\//.test(readFileSync(path, "utf8"));
    });
    expect(wrong).toEqual([]);
  });

  it("every feature explains itself in a CLAUDE.md and has tests", () => {
    for (const feature of features) {
      const dir = join(SRC, "features", feature);
      expect(existsSync(join(dir, "CLAUDE.md")), `${feature}/CLAUDE.md`).toBe(true);
      expect(
        readdirSync(dir).some((name) => /\.test\.tsx?$/.test(name)),
        `${feature}: a test`,
      ).toBe(true);
    }
  });
});

describe("health data stay in memory", () => {
  it("only app/storage.ts may touch the browser's storage, and only app/offline/store.ts IndexedDB", () => {
    const wrong = code.filter((path) => {
      if (/\.test\.tsx?$/.test(path)) return false;
      const text = readFileSync(path, "utf8");
      const plain =
        /\b(localStorage|sessionStorage|document\.cookie)\b/.test(text) && !path.endsWith(join("app", "storage.ts"));
      const database = /\bindexedDB\b/.test(text) && !path.endsWith(join("app", "offline", "store.ts"));
      return plain || database;
    });
    expect(wrong.map((path) => relative(SRC, path))).toEqual([]);
  });

  it("offline, health data go into IndexedDB only sealed (ADR-0163)", () => {
    const offline = code.filter((path) => path.includes(join("app", "offline")) && !/\.test\.tsx?$/.test(path));
    const puts: string[] = [];
    for (const path of offline) {
      for (const match of readFileSync(path, "utf8").matchAll(/store\(\)\.(copy|outbox)\.put\(([^;]+)\)/g)) {
        if (!/await seal\(/.test(match[2] as string)) puts.push(`${relative(SRC, path)}: ${match[0]}`);
      }
    }
    expect(puts).toEqual([]);
    const store = readFileSync(join(SRC, "app", "offline", "store.ts"), "utf8");
    expect(store).toContain("copy: Shelf<Sealed>");
    expect(store).toContain("outbox: Shelf<Sealed>");
  });

  it("the service worker keeps the program and the site's own files only, never an answer of the API", () => {
    const config = readFileSync(join(SRC, "..", "vite.config.ts"), "utf8");
    expect(config).toContain('url.pathname.startsWith("/static/app/assets/")');
    expect(config).not.toMatch(/\/api\//);
    // the one place that puts into the cache: the listed files, at install
    expect(config.match(/cache\.put\(/g)).toHaveLength(1);
    expect(config).toContain("[OFFLINE, OFFLINE_APP, ...STATIC].map((url) => keep(cache, url))");
  });
});

describe("texts", () => {
  it("every text has a German form, and one that addresses the person has both, du and Sie", async () => {
    const problems: string[] = [];
    const catalogues = files(SRC).filter((path) => path.endsWith("messages.ts"));
    for (const path of catalogues) {
      const module = (await import(path)) as { messages: Messages };
      for (const [key, message] of Object.entries(module.messages)) {
        const where = `${relative(SRC, path)}: ${key}`;
        if (!message.de) problems.push(`${where}: no German text`);
        else if (typeof message.de === "string" && INFORMAL.test(message.de))
          problems.push(`${where}: needs du and sie`);
        else if (typeof message.de !== "string" && (!message.de.du || !message.de.sie))
          problems.push(`${where}: a form is empty`);
        else if (typeof message.de !== "string" && INFORMAL.test(message.de.sie))
          problems.push(`${where}: the Sie form says du`);
      }
    }
    expect(problems).toEqual([]);
  });

  it("no visible German or English sentence is written into a component: use messages.ts", () => {
    const wrong: string[] = [];
    for (const path of code.filter((p) => p.endsWith(".tsx") && !p.endsWith(".test.tsx"))) {
      for (const match of readFileSync(path, "utf8").matchAll(
        />\s*([A-ZÄÖÜ][a-zäöüß]+(?: [a-zäöüßA-ZÄÖÜ]+){1,})\s*</g,
      )) {
        wrong.push(`${relative(SRC, path)}: ${match[1]}`);
      }
    }
    expect(wrong).toEqual([]);
  });
});

describe("the server and the app agree", () => {
  it("the app answers exactly the addresses the server hands to it (shared/routes.json)", () => {
    expect(appPaths().sort()).toEqual((routes as { path: string }[]).map((route) => route.path).sort());
  });
});
