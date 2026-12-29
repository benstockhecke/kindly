// The time window of exploring: one state for the two handles, the quick choices, zooming and panning, and the
// named periods (ADR-0028): jump to one, keep the window as one, delete an own one.
import { type FormEvent, useRef, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { DAY, type Named, toTime } from "./boards";
import { clampWindow, MIN_SPAN, type Window, zoomAround } from "./explore";
import { messages } from "./messages";

const t = translator(messages);
const PRESETS = [14, 30, 90, 365, 730, 0];
const YEAR = 365;

function dateText(time: number): string {
  return new Intl.DateTimeFormat(boot().language, { timeZone: "UTC" }).format(new Date(time));
}

export function ExploreWindow(props: {
  window: Window;
  first: number;
  last: number;
  named: Named[];
  onWindow: (window: Window) => void;
  onKeep: (name: string) => Promise<boolean>;
  onDelete: (period: Named) => void;
}) {
  const { first, last } = props;
  const [name, setName] = useState("");
  const keep = useRef<HTMLDetailsElement>(null);
  const [from, to] = [toTime(props.window.start), toTime(props.window.end)];
  const total = Math.max(1, Math.round((last - first) / DAY));
  const [a, z] = [Math.round((from - first) / DAY), Math.round((to - first) / DAY)];
  const days = Math.round((to - from) / DAY) + 1;
  const set = (start: number, end: number) => props.onWindow(clampWindow(start, end, first, last));
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (await props.onKeep(name)) {
      setName("");
      if (keep.current) keep.current.open = false;
    }
  };
  return (
    <div className="window">
      <div className="window-head">
        <span id="window-label">{t("timeWindow")}</span>{" "}
        <output>
          {dateText(from)} – {dateText(to)} · {t("nDays", { n: days })}
        </output>
      </div>
      {/* biome-ignore lint/a11y/useSemanticElements: two handles of one slider, not a form group with a legend */}
      <div className="dual-range" role="group" aria-labelledby="window-label">
        <span className="dual-fill" style={{ left: `${(a / total) * 100}%`, width: `${((z - a) / total) * 100}%` }} />
        <input
          type="range"
          min={0}
          max={total}
          step={1}
          value={a}
          aria-label={t("from")}
          aria-valuetext={dateText(from)}
          onChange={(event) => set(first + Math.min(Number(event.target.value), Math.max(0, z - MIN_SPAN)) * DAY, to)}
        />
        <input
          type="range"
          min={0}
          max={total}
          step={1}
          value={z}
          aria-label={t("to")}
          aria-valuetext={dateText(to)}
          onChange={(event) =>
            set(from, first + Math.max(Number(event.target.value), Math.min(total, a + MIN_SPAN)) * DAY)
          }
        />
      </div>
      <div className="window-row">
        <span className="chips">
          {PRESETS.map((back) => (
            <button
              key={back}
              type="button"
              className="chip"
              aria-pressed={to === last && (back ? days === back : from <= first)}
              onClick={() => set(back ? last - (back - 1) * DAY : first, last)}
            >
              {!back ? t("all") : back % YEAR === 0 ? `${back / YEAR} ${t("yearShort")}` : `${back} ${t("dayShort")}`}
            </button>
          ))}
        </span>
        <span className="window-buttons">
          <button
            type="button"
            className="icon-button"
            aria-label={t("earlier")}
            title={t("earlier")}
            onClick={() => set(from - (to - from) / 2, to - (to - from) / 2)}
          >
            ◀
          </button>
          <button
            type="button"
            className="icon-button"
            aria-label={t("zoomOut")}
            title={t("zoomOut")}
            onClick={() => props.onWindow(zoomAround(props.window, (from + to) / 2, 2, first, last))}
          >
            −
          </button>
          <button
            type="button"
            className="icon-button"
            aria-label={t("zoomIn")}
            title={t("zoomIn")}
            onClick={() => props.onWindow(zoomAround(props.window, (from + to) / 2, 0.5, first, last))}
          >
            +
          </button>
          <button
            type="button"
            className="icon-button"
            aria-label={t("later")}
            title={t("later")}
            onClick={() => set(from + (to - from) / 2, to + (to - from) / 2)}
          >
            ▶
          </button>
        </span>
      </div>
      <div className="window-row named-row">
        {/* biome-ignore lint/a11y/useSemanticElements: a row of chips, not a form group with a legend */}
        <span className="chips" role="group" aria-label={t("yourPeriods")}>
          {props.named.map((period) => (
            <span key={period.key} className="chip-group">
              <button
                type="button"
                className="chip"
                title={`${period.start} – ${period.end}`}
                aria-pressed={props.window.start === period.start && props.window.end === period.end}
                onClick={() => set(Math.max(first, toTime(period.start)), Math.min(last, toTime(period.end)))}
              >
                {period.name}
              </button>
              {period.own && (
                <button
                  type="button"
                  className="chip chip-remove"
                  aria-label={`${t("deletePeriod")}: ${period.name}`}
                  onClick={() => props.onDelete(period)}
                >
                  ×
                </button>
              )}
            </span>
          ))}
        </span>
        <details className="menu named-save" ref={keep}>
          <summary className="button-secondary button-small">{t("keepWindow")}</summary>
          <form className="menu-body menu-form" onSubmit={(event) => void submit(event)}>
            <label htmlFor="id_named_name">{t("periodName")}</label>
            <input
              id="id_named_name"
              type="text"
              maxLength={60}
              required
              placeholder={t("periodExample")}
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
            <button type="submit">{t("keep")}</button>
          </form>
        </details>
      </div>
    </div>
  );
}
