// What every page of the app does when it appears: its title in the tab, and a quiet announcement for screen
// readers, since no page load tells them (ADR-0162: accessibility is the shell's job).
import { useEffect } from "react";
import { boot } from "./boot";

const REGION = "app-announcer";

function announcer(): HTMLElement {
  let region = document.getElementById(REGION);
  if (!region) {
    region = document.createElement("div");
    region.id = REGION;
    region.className = "visually-hidden";
    region.setAttribute("role", "status");
    region.setAttribute("aria-live", "polite");
    document.body.appendChild(region);
  }
  return region;
}

export function usePage(title: string): void {
  useEffect(() => {
    document.title = `${title} · ${boot().brand}`;
    announcer().textContent = title;
  }, [title]);
}
