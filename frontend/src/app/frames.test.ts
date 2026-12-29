import { describe, expect, it } from "vitest";
import { setBoot } from "./boot";
import { frameOf, inThisFrame } from "./frames";

describe("frames", () => {
  it("knows the frame of the app's addresses", () => {
    expect(frameOf("/values/nights/")).toBe("night");
    expect(frameOf("/values/nights/2026-12-10/")).toBe("night");
    expect(frameOf("/values/nights/2026-12-10/more/")).toBeNull();
    expect(frameOf("/settings/")).toBeNull();
  });
  it("changes pages without loading only within the frame the server built", () => {
    setBoot({ frame: "night" });
    expect(inThisFrame("/values/nights/2026-12-09/")).toBe(true);
    setBoot({ frame: "home" });
    expect(inThisFrame("/values/nights/2026-12-09/")).toBe(false);
  });
});
