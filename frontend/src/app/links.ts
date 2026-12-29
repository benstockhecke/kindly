// Links between pages of the same frame, followed inside the app: also links that stand in text the server wrote
// (HTML of its templates), which React does not know as links of its own. Every other link goes its usual way:
// another frame or another site is loaded.
import { useNavigate } from "@tanstack/react-router";
import type { MouseEvent } from "react";
import { boot } from "./boot";
import { frameOf } from "./frames";

/** Whether the app may go to this address itself: an address of the app's, in the frame of this shell. */
export function sameFrame(pathname: string): boolean {
  if (boot().offline) return frameOf(pathname) !== null; // offline every page of the app is the app's (ADR-0163)
  return frameOf(pathname) === boot().frame;
}

/** A click handler for a container: follows a click on a link to a page of the same frame without loading. */
export function useInFrame() {
  const navigate = useNavigate();
  return (event: MouseEvent<HTMLElement>) => {
    const link = (event.target as HTMLElement).closest("a");
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey)
      return;
    if (link.target === "_blank" || link.origin !== window.location.origin || link.search || !sameFrame(link.pathname))
      return;
    event.preventDefault();
    void navigate({ to: link.pathname });
  };
}
