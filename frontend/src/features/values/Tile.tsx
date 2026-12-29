// One value on "My values": the main number, the server's rating in words (or, without one, what the period says),
// the small chart of the chosen period, and where the value comes from. Pointing at the chart names day and value.
import { type PointerEvent, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { amount, numericDay } from "../../app/format";
import { translator } from "../../app/i18n";
import type { ValueTile } from "./api";
import { Mark } from "./Mark";
import { messages } from "./messages";
import { draw, HEIGHT, inPeriod, type Point, type Remark, remark, WIDTH } from "./spark";

const t = translator(messages);

function said(found: Remark): string {
  switch (found.kind) {
    case "none":
      return t("noneInPeriod");
    case "events":
      return t("onDays", { n: `${found.on}/${found.of}` });
    case "days":
      return found.count === 1 ? t("oneDay") : t("daysWithValue", { n: found.count });
    case "nothing":
      return "";
    default:
      return t(found.kind);
  }
}

export function Tile({ tile, period, today, big }: { tile: ValueTile; period: number; today: number; big?: boolean }) {
  const points = useMemo(() => inPeriod(tile.chart, period, today), [tile.chart, period, today]);
  const drawing = useMemo(() => draw(tile.chart, points, period, today), [tile.chart, points, period, today]);
  const [shown, setShown] = useState<{ point: Point; left: number; top: number } | null>(null);
  // the server's words come first; a value it has no words for yet gets a plain line from the period
  const rating = tile.words
    ? tile.words + (tile.guideline ? `, ${t("but")} ${tile.guideline}` : "")
    : said(remark(tile.chart, points));

  function point(event: PointerEvent<SVGSVGElement>) {
    if (!drawing) return;
    const box = event.currentTarget.getBoundingClientRect();
    const px = ((event.clientX - box.left) / (box.width || WIDTH)) * WIDTH;
    setShown({ point: drawing.nearest(px), left: event.clientX + 12, top: event.clientY + 12 });
  }

  return (
    <a
      className={`tile${big ? " tile--big" : ""}${points.length === 0 ? " tile--stale" : ""}`}
      href={tile.href}
      title={tile.name}
    >
      <span className="tile-label">{tile.short}</span>
      <span className="tile-value">
        {tile.value}
        {tile.unit && <span className="tile-unit"> {tile.unit}</span>}
      </span>
      <span className={tile.rated ? `tile-delta tile-rating--${tile.tone}` : "tile-delta"}>{rating}</span>
      <span className="spark" aria-hidden="true">
        {drawing && (
          <svg
            aria-hidden="true"
            viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
            preserveAspectRatio="none"
            className="spark-svg"
            onPointerMove={point}
            onPointerLeave={() => setShown(null)}
          >
            <line x1="5" x2={WIDTH - 5} y1={drawing.medianY} y2={drawing.medianY} className="spark-median" />
            {drawing.path && <path d={drawing.path} className="spark-line" />}
            {drawing.dots.map((dot) => (
              <circle key={`${dot.x}`} cx={dot.x} cy={dot.y} r={dot.r} className="spark-dot" />
            ))}
            <circle cx={drawing.end.x} cy={drawing.end.y} r="3.5" className="spark-end" />
            {shown && (
              <line
                x1={drawing.x(shown.point.t)}
                x2={drawing.x(shown.point.t)}
                y1="0"
                y2={HEIGHT}
                className="spark-cross"
              />
            )}
          </svg>
        )}
      </span>
      <span className="tile-meta">
        {tile.meta} {tile.mark && <Mark mark={tile.mark} />}
      </span>
      {shown &&
        createPortal(
          <div className="chart-tooltip values-tip" style={{ left: shown.left, top: shown.top }}>
            <div className="tt-value">{amount(shown.point.v, tile.chart)}</div>
            <div className="tt-label">{numericDay(new Date(shown.point.t).toISOString().slice(0, 10))}</div>
          </div>,
          document.body,
        )}
    </a>
  );
}
