// A value widget's curve: the line (or dots for few values), the usual range as a band, the latest value as a
// point. Pointing at it names day and value; the card's link stays the click target.
import { type PointerEvent, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { amount, numericDay } from "../../app/format";
import { useWidth } from "../../ui/useWidth";
import type { ValueBody } from "./api";
import { draw, HEIGHT, type Point, toPoints } from "./spark";

interface Shown {
  point: Point;
  left: number;
  top: number;
}

export function Spark({ body }: { body: ValueBody }) {
  const holder = useRef<HTMLSpanElement>(null);
  const width = Math.max(160, useWidth(holder, 240));
  const points = useMemo(() => toPoints(body.series), [body.series]);
  const drawing = useMemo(() => draw(points, body.band, width), [points, body.band, width]);
  const [shown, setShown] = useState<Shown | null>(null);
  const last = points[points.length - 1];

  function point(event: PointerEvent<SVGSVGElement>) {
    if (!drawing) return;
    const box = event.currentTarget.getBoundingClientRect();
    const px = ((event.clientX - box.left) / (box.width || width)) * width;
    setShown({ point: drawing.nearest(px), left: event.clientX + 12, top: event.clientY + 12 });
  }

  return (
    <span className="w-spark" ref={holder} aria-hidden="true">
      {drawing && last && (
        <svg
          aria-hidden="true"
          viewBox={`0 0 ${width} ${HEIGHT}`}
          preserveAspectRatio="none"
          className="spark-svg"
          onPointerMove={point}
          onPointerLeave={() => setShown(null)}
        >
          {drawing.band && (
            <rect
              x={drawing.left}
              y={drawing.band.y}
              width={drawing.inner}
              height={drawing.band.height}
              className="spark-band"
            />
          )}
          {drawing.path && <path d={drawing.path} className="spark-line" />}
          {drawing.dots.map((dot) => (
            <circle key={dot.x} cx={dot.x} cy={dot.y} r="3" className="spark-dot" />
          ))}
          <circle cx={drawing.x(last.t)} cy={drawing.y(last.v)} r="4" className="spark-end" />
          {shown && (
            <>
              <line
                x1={drawing.x(shown.point.t)}
                x2={drawing.x(shown.point.t)}
                y1="6"
                y2={HEIGHT - 6}
                className="spark-cross"
              />
              <circle cx={drawing.x(shown.point.t)} cy={drawing.y(shown.point.v)} r="4" className="spark-end" />
            </>
          )}
        </svg>
      )}
      {shown &&
        createPortal(
          <div className="chart-tooltip home-tip" style={{ left: shown.left, top: shown.top }}>
            <div className="tt-value">{amount(shown.point.v, body)}</div>
            <div className="tt-label">{numericDay(new Date(shown.point.t).toISOString().slice(0, 10))}</div>
          </div>,
          document.body,
        )}
    </span>
  );
}
