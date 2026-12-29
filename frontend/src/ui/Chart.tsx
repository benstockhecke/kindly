// A chart of the analyses in a box that gives it its size (a widget, later a page): drawn by the site's chart
// library for the box's width and height, again when the box changes. Notes and legends under the chart take as
// many lines as the width needs: the chart shrinks until they fit.
import { useEffect, useRef } from "react";
import { chartLibrary } from "./charts";
import "./chart.css";
import { useMedia } from "./useMedia";
import { useWidth } from "./useWidth";

const NARROW = "(max-width: 50rem)";
const NARROW_HEIGHT = 260;
const LOWEST = 80;

export function Chart({ chart, periods, label }: { chart: unknown; periods: unknown[]; label?: string }) {
  const holder = useRef<HTMLElement>(null);
  const width = useWidth(holder, 0);
  const narrow = useMedia(NARROW);

  // biome-ignore lint/correctness/useExhaustiveDependencies: the width is the reason to draw again
  useEffect(() => {
    const element = holder.current;
    const library = chartLibrary();
    if (!element || !library) return;
    element.textContent = "";
    const height = narrow ? NARROW_HEIGHT : Math.max(LOWEST, element.clientHeight);
    library.draw(element, chart, periods, { height, noTable: true });
    const over = element.scrollHeight - element.clientHeight;
    if (!narrow && over > 0) {
      element.textContent = "";
      library.draw(element, chart, periods, { height: Math.max(LOWEST, height - over - 4), noTable: true });
    }
    return () => {
      element.textContent = "";
    };
  }, [chart, periods, width, narrow]);

  // a figure either way: with a label it is announced by it, without one the widget's title names it
  return <figure className="w-chart" ref={holder} aria-label={label} />;
}
