// Frames (ADR-0162, stage 1): head, menu and tabs above the content still come from the server. A frame is a group
// of the app's pages that share them (core/spa.py: shell(frame)). Within a frame the app changes pages itself;
// a page of another frame is loaded from the server, so its tabs are right.
import routes from "../../../shared/routes.json";
import { boot } from "./boot";

const known = (routes as { path: string; frame: string }[]).map((route) => ({
  frame: route.frame,
  // "/values/nights/$day/" answers "/values/nights/2026-12-10/"
  pattern: new RegExp(`^${route.path.replace(/\$[a-z_]+/g, "[^/]+")}?$`),
}));

/** The frame of an address of the app, or null when the app does not answer it. */
export function frameOf(pathname: string): string | null {
  return known.find((route) => route.pattern.test(pathname))?.frame ?? null;
}

/** Whether the app may show this address without loading a page. */
export function inThisFrame(pathname: string): boolean {
  if (boot().offline) return true; // without a network there is no page of the server to load (ADR-0163)
  const frame = frameOf(pathname);
  return frame === null || frame === boot().frame;
}
