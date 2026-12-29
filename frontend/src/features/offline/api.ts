// Offline use at the server (the contract: /api/v1/offline; server: src/offline/api.py): the devices of the person.
// The keys of a device never go there.
import { queryOptions } from "@tanstack/react-query";
import { api, unwrap } from "../../api/client";

export const DEVICES_KEY = ["offline", "devices"] as const;

export function devicesQuery() {
  return queryOptions({ queryKey: DEVICES_KEY, queryFn: () => unwrap(api.GET("/api/v1/offline/devices")) });
}

export function registerDevice(device: string, label: string) {
  return unwrap(api.POST("/api/v1/offline/devices", { body: { device, label } }));
}

export function removeDevice(device: string) {
  return unwrap(api.DELETE("/api/v1/offline/devices/{device}", { params: { path: { device } } }));
}

/** "iPhone · Safari": what the browser says about itself, shortened; nothing else of the device. */
export function deviceLabel(agent: string): string {
  const device = /iPhone/.test(agent)
    ? "iPhone"
    : /iPad/.test(agent)
      ? "iPad"
      : /Android/.test(agent)
        ? "Android"
        : /Mac OS X|Macintosh/.test(agent)
          ? "Mac"
          : /Windows/.test(agent)
            ? "Windows"
            : /Linux/.test(agent)
              ? "Linux"
              : "";
  const browser = /Edg\//.test(agent)
    ? "Edge"
    : /Firefox\//.test(agent)
      ? "Firefox"
      : /Chrome\/|CriOS\//.test(agent)
        ? "Chrome"
        : /Safari\//.test(agent)
          ? "Safari"
          : "";
  return [device, browser].filter(Boolean).join(" · ");
}
