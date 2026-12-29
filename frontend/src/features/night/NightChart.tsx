// The night's rows on one shared time axis (ADR-0161): sleep and mask as bars, each kind of event in a row of its
// own, then one row per quantity with its own scale; the device and the watch share a row where the unit is the
// same. A crosshair reads every value at one time, with the pointer or the arrow keys.
import { type KeyboardEvent, type PointerEvent, useMemo, useRef, useState } from "react";
import { clock, number } from "../../app/format";
import { translator } from "../../app/i18n";
import type { Night, NightSeries } from "./api";
import { messages } from "./messages";
import { BOX, linePaths, nearest, niceScale, type Scale, xOf, yOf } from "./scale";

const t = translator(messages);
const KINDS = ["obstructive", "central", "hypopnea", "other"] as const;
const QUANTITIES = ["leak", "pressure", "resp_rate", "pulse", "spo2"] as const;
const FROM_ZERO = new Set<string>(["leak", "pressure"]);

interface Row {
  key: (typeof QUANTITIES)[number];
  unit: string;
  scale: Scale;
  series: NightSeries[];
}

function seconds(iso: string): number {
  return Math.round(new Date(iso).getTime() / 1000);
}

export function rowsOf(night: Night): Row[] {
  return QUANTITIES.flatMap((key) => {
    const series = night.series.filter((s) => s.key === key);
    const values = series.flatMap((s) => s.points.map((p) => p[1]));
    const first = series[0];
    if (!first || !values.length) return [];
    return [
      { key, unit: first.unit, series, scale: niceScale(Math.min(...values), Math.max(...values), FROM_ZERO.has(key)) },
    ];
  });
}

function VerticalGrid({ hours, start, end, height }: { hours: number[]; start: number; end: number; height: number }) {
  return hours.map((h) => (
    <line key={h} className="night-vline" x1={xOf(h, start, end)} x2={xOf(h, start, end)} y1={0} y2={height} />
  ));
}

export function NightChart({ night }: { night: Night }) {
  const start = seconds(night.start as string);
  const end = seconds(night.end as string);
  const hours = useMemo(() => {
    const found: number[] = [];
    for (let h = start; h <= end; h += 3600) found.push(h);
    return found;
  }, [start, end]);
  const rows = useMemo(() => rowsOf(night), [night]);
  const kinds = KINDS.filter((kind) => kind !== "other" || night.events.some((e) => e.kind === "other"));
  const sources = new Set([...night.spans.map((s) => s.source), ...night.series.map((s) => s.source)]);
  const plot = useRef<HTMLDivElement>(null);
  const [at, setAt] = useState<number | null>(null);

  const clamp = (value: number) => Math.max(start, Math.min(end, value));
  function onPointer(event: PointerEvent<HTMLElement>) {
    const box = plot.current?.getBoundingClientRect();
    if (!box || event.clientX < box.left || event.clientX > box.right) return setAt(null);
    setAt(clamp(start + ((event.clientX - box.left) / box.width) * (end - start)));
  }
  function onKey(event: KeyboardEvent<HTMLElement>) {
    const step = event.shiftKey ? 3600 : 300;
    if (event.key === "ArrowRight") setAt(clamp((at ?? start) + step));
    else if (event.key === "ArrowLeft") setAt(clamp((at ?? end) - step));
    else if (event.key === "Escape") setAt(null);
    else return;
    event.preventDefault();
  }

  return (
    <section className="night-chart" aria-labelledby="night-chart-title">
      <div className="night-chart-head">
        <h2 id="night-chart-title">{t("oneAxis")}</h2>
        <p className="night-legend">
          {sources.has("device") && (
            <span>
              <i className="night-key night-key--device" />
              {t("device")}
            </span>
          )}
          {sources.has("watch") && (
            <span>
              <i className="night-key night-key--watch" />
              {t("watch")}
            </span>
          )}
        </p>
      </div>
      <figure
        className="night-rows"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: the rows take the arrow keys for the crosshair
        tabIndex={0}
        aria-describedby="night-howto"
        onPointerMove={onPointer}
        onPointerLeave={() => setAt(null)}
        onKeyDown={onKey}
        onBlur={() => setAt(null)}
      >
        <div className="night-row night-row--axis" aria-hidden="true">
          <span className="night-name" />
          <div className="night-plot night-axis" ref={plot}>
            {hours.map((h, index) => (
              <span key={h} className={index === hours.length - 1 ? "night-axis-end" : undefined}>
                {clock(h).slice(0, 2)}
              </span>
            ))}
          </div>
          <span className="night-scale" />
        </div>

        {night.spans.map((span) => (
          <div className="night-row night-row--span" key={span.key}>
            <span className="night-name">
              {t(span.key)}
              <small>{span.intervals.map((i) => `${clock(i.start)}–${clock(i.end)}`).join(", ")}</small>
            </span>
            <div className="night-plot">
              <svg viewBox="0 0 1000 10" preserveAspectRatio="none" aria-hidden="true">
                <VerticalGrid hours={hours} start={start} end={end} height={10} />
                {span.intervals.map((i) => {
                  const x = xOf(seconds(i.start), start, end);
                  const width = Math.max(xOf(seconds(i.end), start, end) - x, 3);
                  return (
                    <rect
                      key={i.start}
                      className={`night-bar night-bar--${span.source}`}
                      x={x}
                      width={width}
                      y={2}
                      height={6}
                    />
                  );
                })}
              </svg>
            </div>
            <span className="night-scale" />
          </div>
        ))}

        {night.events_recorded && <div className="night-group-title">{t("eventsGroup")}</div>}
        {night.events_recorded &&
          kinds.map((kind) => {
            const events = night.events.filter((e) => e.kind === kind);
            return (
              <div className="night-row night-row--event" key={kind}>
                <span className="night-name">{t(kind)}</span>
                <div className="night-plot">
                  <svg viewBox="0 0 1000 10" preserveAspectRatio="none" aria-hidden="true">
                    <VerticalGrid hours={hours} start={start} end={end} height={10} />
                    {events.map((e) => {
                      const x = xOf(seconds(e.at), start, end);
                      return <line key={e.at} className="night-tick" x1={x} x2={x} y1={1.5} y2={8.5} />;
                    })}
                  </svg>
                </div>
                <span className="night-scale">
                  <strong>{events.length}</strong>
                </span>
              </div>
            );
          })}

        {rows.map((row) => (
          <div className="night-row night-row--line" key={row.key}>
            <span className="night-name">
              {t(row.key)}
              <small>{row.unit}</small>
            </span>
            <div className="night-plot">
              <svg viewBox={`0 0 ${BOX.width} ${BOX.height}`} preserveAspectRatio="none" aria-hidden="true">
                <VerticalGrid hours={hours} start={start} end={end} height={BOX.height} />
                {row.scale.ticks.map((tick) => (
                  <line
                    key={tick}
                    className="night-hline"
                    x1={0}
                    x2={BOX.width}
                    y1={yOf(tick, row.scale)}
                    y2={yOf(tick, row.scale)}
                  />
                ))}
                {row.series.flatMap((s) =>
                  linePaths(s.points, start, end, row.scale, s.gap).map((points) => (
                    <polyline
                      key={`${s.source}-${points.slice(0, 24)}`}
                      className={`night-line night-line--${s.source}`}
                      points={points}
                    />
                  )),
                )}
              </svg>
            </div>
            <span className="night-scale">
              <svg className="night-ticks" viewBox="0 0 48 72" aria-hidden="true">
                {row.scale.ticks.map((tick) => (
                  <text key={tick} x={4} y={yOf(tick, row.scale) * 0.72}>
                    {number(tick)}
                  </text>
                ))}
              </svg>
            </span>
          </div>
        ))}

        {at !== null && <Crosshair night={night} rows={rows} at={at} start={start} end={end} plot={plot.current} />}
      </figure>
      <p className="muted small" id="night-howto">
        {t("howTo")} {t("noAssessment")}
      </p>
    </section>
  );
}

function Crosshair(props: {
  night: Night;
  rows: Row[];
  at: number;
  start: number;
  end: number;
  plot: HTMLDivElement | null;
}) {
  const { night, rows, at, start, end, plot } = props;
  const container = plot?.parentElement?.parentElement;
  if (!plot || !container) return null;
  const box = plot.getBoundingClientRect();
  const outer = container.getBoundingClientRect();
  const x = box.left - outer.left + ((at - start) / (end - start)) * box.width;
  const right = x > outer.width / 2;
  const values = rows.flatMap((row) =>
    row.series.flatMap((s) => {
      const found = nearest(s.points, at, s.reach);
      return found
        ? [
            {
              id: `${row.key}-${s.source}`,
              source: s.source,
              label: t(row.key),
              text: `${number(found[1])} ${row.unit}`,
            },
          ]
        : [];
    }),
  );
  const events = night.events.filter((e) => Math.abs(new Date(e.at).getTime() / 1000 - at) <= 60);
  return (
    <>
      <div className="night-cross" style={{ left: x }} aria-hidden="true" />
      <div className="night-tip" role="status" style={right ? { right: outer.width - x + 12 } : { left: x + 12 }}>
        <p>
          <strong>{clock(at)}</strong>
        </p>
        {values.length || events.length ? (
          <dl>
            {values.map((v) => (
              <div key={v.id}>
                <dt>
                  <i className={`night-key night-key--${v.source}`} />
                  {v.label}
                </dt>
                <dd>{v.text}</dd>
              </div>
            ))}
            {events.map((e) => (
              <div key={e.at}>
                <dt>{t("tipEvent")}</dt>
                <dd>{t(e.kind)}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p>{t("tipNothing")}</p>
        )}
      </div>
    </>
  );
}
