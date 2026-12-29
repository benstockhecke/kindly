// A link from elsewhere names a place on the page ("#today", "#now-pain.now"): once the page's data are shown, go
// there and, if it is a field, put the focus on it (ADR-0166: a tile lands where the one value is noted).
import { useEffect, useRef } from "react";

export function useArrival(ready: boolean): void {
  const arrived = useRef(false);
  useEffect(() => {
    if (!ready || arrived.current || !window.location.hash) return;
    arrived.current = true;
    const target = document.getElementById(decodeURIComponent(window.location.hash.slice(1)));
    if (!target) return;
    target.scrollIntoView?.({ block: "center" });
    if (target.matches("input, select, textarea, button")) target.focus({ preventScroll: true });
  }, [ready]);
}
