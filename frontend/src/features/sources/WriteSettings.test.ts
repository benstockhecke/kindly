import { describe, expect, it } from "vitest";
import type { WriteSetting } from "./api";
import { offered, withParents } from "./WriteSettings";

const level = (key: string, parent: string, choices: [string, string, string][]): WriteSetting =>
  ({
    key,
    label: key,
    kind: "choice",
    parent,
    help: "",
    value: "",
    choices: choices.map(([value, label, above]) => ({ value, label, parent: above })),
  }) as WriteSetting;

describe("the levels of a task service (workspace, space, folder, list)", () => {
  const space = level("space", "workspace", [["s1", "Privat", "t1"]]);
  const list = level("list", "folder", [
    ["", "Nicht gewählt", ""],
    ["l1", "Termine", "f1"],
  ]);
  const settings = [
    level("workspace", "", [["t1", "Ben", ""]]),
    space,
    level("folder", "space", [["f1", "Gesundheit", "s1"]]),
    list,
  ];

  it("offers the spaces and folders when nothing is stored yet", () => {
    const values = withParents(settings);
    expect(values).toMatchObject({ workspace: "t1", space: "s1", folder: "f1", list: "" });
    expect(offered(space, values).map((c) => c.value)).toEqual(["s1"]);
    expect(offered(list, values).map((c) => c.value)).toEqual(["", "l1"]);
  });

  it("keeps a list chosen before with what lies above it", () => {
    const chosen = settings.map((s) => (s.key === "list" ? { ...s, value: "l1" } : s));
    expect(withParents(chosen)).toMatchObject({ workspace: "t1", space: "s1", folder: "f1", list: "l1" });
  });
});

describe("fields with several ticks (Outlook's calendars)", () => {
  it("keeps the ticks as they are stored (request, 2026-12-17: the ticks were gone when the menu opened again)", () => {
    const calendars = {
      ...level("plan_calendars", "", [
        ["private", "Kalender", ""],
        ["planung", "Planung", ""],
      ]),
      kind: "multi",
      value: ["planung"],
    } as WriteSetting;
    const none = { ...calendars, key: "read_calendars", value: [] } as WriteSetting;
    expect(withParents([calendars, none])).toEqual({ plan_calendars: ["planung"], read_calendars: [] });
  });
});
