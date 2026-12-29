// A box the site's chart library draws into as the caller says (a line with its description, a whole board
// chart): drawn again when the box's width or what is drawn changes. For charts with their own height; a chart
// that has to fit a given box is ui/Chart.tsx.
import { useEffect, useRef } from "react";
import { chartLibrary } from "./charts";
import { useWidth } from "./useWidth";

type Library = NonNullable<ReturnType<typeof chartLibrary>>;

export function Drawn({
  draw,
  className,
  busy = false,
}: {
  draw: (library: Library, holder: HTMLElement) => void;
  className: string;
  busy?: boolean;
}) {
  const holder = useRef<HTMLDivElement>(null);
  const width = useWidth(holder, 0);

  // biome-ignore lint/correctness/useExhaustiveDependencies: the width is the reason to draw again
  useEffect(() => {
    const element = holder.current;
    const library = chartLibrary();
    if (!element || !library) return;
    element.textContent = "";
    draw(library, element);
    return () => {
      element.textContent = "";
    };
  }, [draw, width]);

  return <div ref={holder} className={busy ? `${className} is-loading` : className} aria-live="polite" />;
}
