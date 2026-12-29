// The widgets on their grid, the same while arranging as when looking (request, 2026-12-12: "WYSIWYG"). The arranged
// layout gives the order, columns and widths; a widget is at least as tall as its content (measured, in fine rows), a chart
// as tall as arranged; heights are whole rows of the grid (layout.shownRows). A widget is dragged by its
// bar and resized at its lower right corner; the arrows and size buttons are in its settings (WCAG 2.5.7).
import {
  type CSSProperties,
  type ReactNode,
  type PointerEvent as ReactPointerEvent,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { useWidth } from "../../ui/useWidth";
import { PhoneTools, Tools } from "./Arrange";
import type { Place, Widget } from "./api";
import {
  COLUMNS,
  dragged,
  fitted,
  flowed,
  GAP,
  NARROW,
  PER_ROW,
  ROW,
  type Size,
  type Step,
  sameLayout,
  storedRows,
} from "./layout";

const ANY_SIZE: Size = { min: [1, 1], max: [COLUMNS, 12] };

export interface Arranging {
  sizes: Record<string, Size>;
  added: string | null; // a widget just added: marked for a moment
  onPreview: (layout: Place[]) => void; // while dragging
  onCommit: (layout: Place[]) => void; // dropped at a new place or size
  onStep: (id: string, how: Step) => void;
  onRemove: (id: string) => void;
  onSettings: (id: string) => void;
}

interface GridProps {
  widgets: Widget[];
  render: (widget: Widget) => ReactNode;
  arranging?: Arranging | null;
  onPhone?: OnPhone | null; // on a phone while customizing: settings and removing only
}

export interface OnPhone {
  onRemove: (id: string) => void;
  onSettings: (id: string) => void;
}

const placeOf = ({ id, x, y, w, h }: Widget): Place => ({ id, x, y, w, h });

const SMALLEST = 0.85; // about 13 px: below that it is no longer readable
const STEP = 0.05;
const BROWSER_FONT = 16; // px; larger: the person set a bigger font, which is never scaled back

function unfit(body: HTMLElement) {
  body.style.removeProperty("--fit");
  body.classList.remove("is-scrolling");
  body.removeAttribute("tabindex");
}

/** Content that does not fit its widget is scaled down step by step, never cut: but never below 85 %, and not at
 * all when the person set a larger font in the browser. What then still does not fit can be scrolled, by keyboard
 * too (WCAG 1.4.4, 1.4.12). The stylesheet reads the factor as --fit. */
export function fitBody(body: HTMLElement, ownFont: boolean): void {
  unfit(body);
  const over = () => body.scrollHeight > body.clientHeight + 1;
  for (let factor = 1; !ownFont && over() && factor > SMALLEST; ) {
    factor = Math.round((factor - STEP) * 100) / 100;
    body.style.setProperty("--fit", String(factor));
  }
  if (over()) {
    body.classList.add("is-scrolling");
    body.setAttribute("tabindex", "0");
  }
}

export function Grid({ widgets, render, arranging = null, onPhone }: GridProps) {
  const grid = useRef<HTMLDivElement>(null);
  const width = useWidth(grid, 0);
  const [moving, setMoving] = useState<{ id: string; mode: "move" | "resize" } | null>(null);
  const key = `${width}:${widgets.map((w) => `${w.id}.${w.x}.${w.y}.${w.w}.${w.h}`).join("|")}`;
  const [natural, setNatural] = useState<Record<string, number>>({});
  const layout = fitted(widgets, natural);

  // the height of each widget's content; a chart has none of its own (it is drawn for its box)
  const measure = useRef(() => {});
  const latest = useRef<Record<string, number>>({}); // the last measurement, already at the current widths
  measure.current = () => {
    if (!grid.current) return;
    const found: Record<string, number> = {};
    if (!window.matchMedia?.(NARROW).matches) {
      for (const section of grid.current.querySelectorAll<HTMLElement>("[data-widget]")) {
        if (section.querySelector(".w-chart")) continue;
        // its content's height, not its place's; the body must not flex either: WebKit (Safari, every browser on an
        // iPad) otherwise keeps the body as tall as it was laid out, and a widget made wider never got lower again
        const body = section.querySelector<HTMLElement>(":scope > .widget-body");
        section.style.alignSelf = "start";
        body?.style.setProperty("flex", "none");
        const height = section.offsetHeight;
        body?.style.removeProperty("flex");
        section.style.removeProperty("align-self");
        if (height > 0) found[section.dataset.widget as string] = height; // 0: not laid out (no stylesheet)
      }
    }
    latest.current = found;
    setNatural((before) => (sameHeights(before, found) ? before : found));
  };
  // biome-ignore lint/correctness/useExhaustiveDependencies: the width and the arrangement are the reasons to measure
  useLayoutEffect(() => measure.current(), [key]);
  // and whenever a widget's content changes its height (an example under a slider, a chart drawn, data loaded)
  const ids = widgets.map((w) => w.id).join("|");
  // biome-ignore lint/correctness/useExhaustiveDependencies: the widgets present are the ones to watch
  useEffect(() => {
    if (!grid.current || typeof ResizeObserver === "undefined") return;
    let waiting = 0;
    const watch = new ResizeObserver(() => {
      window.cancelAnimationFrame(waiting);
      waiting = window.requestAnimationFrame(() => measure.current());
    });
    for (const section of grid.current.querySelectorAll("[data-widget]")) watch.observe(section);
    return () => {
      watch.disconnect();
      window.cancelAnimationFrame(waiting);
    };
  }, [ids]);

  // while arranging, the stored rows follow what is shown (request, 2026-12-12: after widening, the height "entsprechend
  // angepasst … plus minus eine Stufe Toleranz"): made wider or narrower, a widget takes the rows its content needs
  // (within its kind's sizes) as soon as it has been measured at the new width; otherwise never fewer than the content
  // needs, and at most one more. The corner starts from there.
  const settled = useRef("");
  const widths = useRef<Record<string, number>>({});
  // biome-ignore lint/correctness/useExhaustiveDependencies: the measured heights and the arrangement are the reasons
  useEffect(() => {
    if (!arranging || moving) return;
    // the layout effect measured at the new widths before this effect runs
    const fitting = widgets.map((w) => {
      const before = widths.current[w.id];
      widths.current[w.id] = w.w;
      const pixels = latest.current[w.id];
      if (pixels === undefined) return placeOf(w);
      const size = arranging.sizes[w.type] ?? ANY_SIZE;
      return { ...placeOf(w), h: storedRows(pixels, w.h, size, before !== undefined && before !== w.w) };
    });
    // the widgets below follow, as they are shown (layout.flowed): the room no longer needed closes
    const flowing = flowed(widgets.map(placeOf), Object.fromEntries(fitting.map((f) => [f.id, f.h])));
    const changed = flowing.some((f, n) => f.h !== widgets[n]?.h || f.y !== widgets[n]?.y);
    const mark = JSON.stringify(fitting.map((f) => [f.id, f.h]));
    if (changed && settled.current !== mark) {
      settled.current = mark; // once per change of heights: never a loop of stores, never a creep downwards
      arranging.onCommit(flowing);
    }
  }, [natural, arranging === null, moving, key]);

  // what still does not fit (a chart's notes in a small box) is scaled down; phones: widgets grow only
  const refit = useRef(() => {});
  refit.current = () => {
    if (!grid.current) return;
    const bodies = grid.current.querySelectorAll<HTMLElement>("[data-widget] > .widget-body");
    if (window.matchMedia?.(NARROW).matches) {
      bodies.forEach(unfit);
      return;
    }
    const ownFont = Number.parseFloat(window.getComputedStyle(document.documentElement).fontSize) > BROWSER_FONT;
    for (const body of bodies) fitBody(body, ownFont);
  };
  // after every render: a widget's content can change without its place changing
  useLayoutEffect(() => refit.current());
  // and when a widget fills in later without the grid rendering again (a chart drawn, a picture loaded)
  useEffect(() => {
    if (!grid.current || typeof MutationObserver === "undefined") return;
    let waiting = 0;
    const later = () => {
      window.cancelAnimationFrame(waiting);
      waiting = window.requestAnimationFrame(() => {
        measure.current(); // content changed: its height may have too
        refit.current();
      });
    };
    const watch = new MutationObserver(later); // content only: the marks fitBody sets are attributes
    watch.observe(grid.current, { childList: true, subtree: true, characterData: true });
    return () => {
      watch.disconnect();
      window.cancelAnimationFrame(waiting);
    };
  }, []);

  useLayoutEffect(() => {
    if (!arranging?.added) return;
    grid.current?.querySelector(`[data-widget="${arranging.added}"]`)?.scrollIntoView?.({ block: "center" });
  }, [arranging?.added]);

  function track(event: ReactPointerEvent<HTMLElement>, id: string, mode: "move" | "resize") {
    if (!arranging || event.button !== 0 || (event.target as Element).closest("button") || !grid.current) return;
    event.preventDefault();
    const target = event.currentTarget;
    const start = widgets.map(placeOf);
    const size = arranging.sizes[widgets.find((w) => w.id === id)?.type ?? ""] ?? ANY_SIZE;
    const column = (grid.current.getBoundingClientRect().width - GAP * (COLUMNS - 1)) / COLUMNS + GAP;
    const from = { x: event.clientX, y: event.clientY };
    let latest = start;
    try {
      target.setPointerCapture(event.pointerId); // the drag goes on when the pointer leaves the bar
    } catch {
      // the pointer is gone already (a very short tap): the listeners below end the drag
    }
    window.getSelection?.()?.removeAllRanges(); // nothing stays marked (a long press on iOS selects)
    setMoving({ id, mode });
    const move = (e: PointerEvent) => {
      const dx = Math.round((e.clientX - from.x) / column);
      const dy = Math.round((e.clientY - from.y) / (ROW + GAP));
      latest = dragged(start, id, mode, dx, dy, size);
      arranging.onPreview(latest);
    };
    const up = () => {
      target.removeEventListener("pointermove", move);
      target.removeEventListener("pointerup", up);
      target.removeEventListener("pointercancel", up); // the browser took the touch over (a scroll)
      setMoving(null);
      if (!sameLayout(latest, start)) arranging.onCommit(latest);
    };
    target.addEventListener("pointermove", move);
    target.addEventListener("pointerup", up);
    target.addEventListener("pointercancel", up);
  }

  const rows = layout.reduce((most, w) => Math.max(most, w.y + w.h), 1) + (arranging ? 2 * PER_ROW : 0);
  return (
    <div className="home-grid home-grid--fitted" ref={grid} style={{ "--rows": rows } as CSSProperties}>
      {arranging && (
        // the cells of the grid while arranging, so a widget can be put anywhere (request, 2026-12-18: "wieder ein Raster")
        <div className="home-cells" aria-hidden="true">
          {Array.from({ length: COLUMNS * Math.ceil(rows / PER_ROW) }, (_, n) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: the cells are only places, all alike
            <span key={n} />
          ))}
        </div>
      )}
      {layout.map((w) => {
        const row = w.y + 1;
        const state = moving?.id === w.id ? (moving.mode === "move" ? " is-moving" : " is-resizing") : "";
        const fresh = arranging?.added === w.id ? " is-new" : "";
        return (
          <section
            key={w.id}
            data-widget={w.id}
            className={`widget widget--${w.type} gx-${w.x + 1} gw-${w.w}${state}${fresh}`}
            style={{ "--y": row, "--h": w.h, "--phone": w.phone } as CSSProperties}
            aria-label={w.title}
          >
            <header className="widget-bar" onPointerDown={(event) => track(event, w.id, "move")}>
              <h2 className="widget-title">{w.title}</h2>
              {!arranging && onPhone && (
                <PhoneTools
                  name={w.title}
                  onSettings={() => onPhone.onSettings(w.id)}
                  onRemove={() => onPhone.onRemove(w.id)}
                />
              )}
              {arranging && (
                <Tools
                  onStep={(how) => arranging.onStep(w.id, how)}
                  onSettings={() => arranging.onSettings(w.id)}
                  onRemove={() => arranging.onRemove(w.id)}
                />
              )}
            </header>
            <div className="widget-body">{render(w)}</div>
            {arranging && (
              <span
                className="widget-resize"
                aria-hidden="true"
                onPointerDown={(event) => track(event, w.id, "resize")}
              />
            )}
          </section>
        );
      })}
    </div>
  );
}

function sameHeights(a: Readonly<Record<string, number>>, b: Readonly<Record<string, number>>): boolean {
  const keys = Object.keys(a);
  return (
    keys.length === Object.keys(b).length &&
    keys.every((k) => b[k] !== undefined && Math.abs((a[k] ?? 0) - (b[k] ?? 0)) < 1)
  );
}
