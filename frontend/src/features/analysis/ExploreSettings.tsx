// The finer settings of exploring, folded away so that the chart comes first (DR-08): smoothing, the delay of Y,
// the layers over a line, what to compare with, and how the chart is drawn. Each only where its kind of chart
// uses it.
import type { ReactNode } from "react";
import { translator } from "../../app/i18n";
import type { Explore } from "./api";
import type { Named } from "./boards";
import type { View } from "./explore";
import { messages } from "./messages";

const t = translator(messages);
const MOST_AVERAGES = 2;
const LAGS = ["lag0", "lag1", "lag2", "lag3"] as const;

function Pick(props: {
  label: string;
  value: string;
  options: Record<string, string>;
  onChange: (value: string) => void;
}) {
  return (
    <label>
      {props.label}{" "}
      <select value={props.value} onChange={(event) => props.onChange(event.target.value)}>
        {Object.entries(props.options).map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

function Slide(props: {
  id: string;
  label: string;
  min: number;
  max: number;
  value: number;
  text: string;
  onChange: (value: number) => void;
}) {
  return (
    <div className="slider">
      <label htmlFor={props.id}>{props.label}</label>
      <input
        id={props.id}
        type="range"
        min={props.min}
        max={props.max}
        step={1}
        value={props.value}
        aria-valuetext={props.text}
        onChange={(event) => props.onChange(Number(event.target.value))}
      />
      <output htmlFor={props.id}>{props.text}</output>
    </div>
  );
}

export function ExploreSettings({
  page,
  view,
  named,
  onChange,
}: {
  page: Explore;
  view: View;
  named: Named[];
  onChange: (change: Partial<View>) => void;
}) {
  const options = page.options;
  const only = (kinds: string[], content: ReactNode) => (kinds.includes(view.view) ? content : null);
  const names = Object.fromEntries(
    view.codes.map((code, n) => [String(n), options.values.find((value) => value.code === code)?.name ?? code]),
  );
  const compare = {
    "": t("compareNone"),
    year: t("compareYear"),
    ...Object.fromEntries(named.map((period) => [period.key, period.name])),
  };
  // up to two averages; a third replaces the older choice
  const toggle = (days: number) =>
    onChange({
      ma: view.ma.includes(days) ? view.ma.filter((other) => other !== days) : [...view.ma, days].slice(-MOST_AVERAGES),
    });
  return (
    <details className="explore-more">
      <summary>{t("moreSettings")}</summary>
      <div className="explore-more-body">
        <Slide
          id="id_smooth"
          label={t("smoothing")}
          min={1}
          max={page.max_window}
          value={view.smooth}
          text={view.smooth > 1 ? t("smoothDays", { n: view.smooth }) : t("smoothOff")}
          onChange={(smooth) => onChange({ smooth })}
        />
        {only(
          ["scatter"],
          <Slide
            id="id_lag"
            label={t("yMeasured")}
            min={0}
            max={3}
            value={view.lag}
            text={t(LAGS[view.lag] ?? "lag0")}
            onChange={(lag) => onChange({ lag })}
          />,
        )}
        {only(
          ["line"],
          <div className="layers-row explore-layers">
            <span className="layers-label">{t("moving")}</span>
            <span className="chips">
              {options.ma_windows.map((days) => (
                <button
                  key={days}
                  type="button"
                  className="chip"
                  aria-pressed={view.ma.includes(days)}
                  onClick={() => toggle(days)}
                >
                  {t("nDays", { n: days })}
                </button>
              ))}
            </span>
            <label className="check">
              <input
                type="checkbox"
                checked={view.trend}
                onChange={(event) => onChange({ trend: event.target.checked })}
              />{" "}
              {t("trendLineLayer")}
            </label>
            <label className="check">
              <input
                type="checkbox"
                checked={view.curve}
                onChange={(event) => onChange({ curve: event.target.checked })}
              />{" "}
              {t("trendCurve")}
            </label>
          </div>,
        )}
        {only(
          ["scatter"],
          <button
            type="button"
            className="button-secondary"
            onClick={() =>
              view.codes.length >= 2 &&
              onChange({ codes: [view.codes[1] ?? "", view.codes[0] ?? "", ...view.codes.slice(2)] })
            }
          >
            ⇄ {t("swap")}
          </button>,
        )}
        <span className="compare-with">
          <Pick
            label={t("compareWith")}
            value={view.compare in compare ? view.compare : ""}
            options={compare}
            onChange={(value) => onChange({ compare: value })}
          />
        </span>
        <div className="explore-selects">
          {only(
            ["line"],
            <Pick
              label={t("shownAs")}
              value={view.mark}
              options={options.marks}
              onChange={(mark) => onChange({ mark })}
            />,
          )}
          {only(
            ["line"],
            <Pick
              label={t("scale")}
              value={view.scale}
              options={options.scales}
              onChange={(scale) => onChange({ scale })}
            />,
          )}
          {only(
            ["line"],
            <Pick
              label={t("resolution")}
              value={view.res}
              options={options.resolutions}
              onChange={(res) => onChange({ res })}
            />,
          )}
          {only(
            ["box"],
            <Pick
              label={t("boxes")}
              value={view.group}
              options={options.groups}
              onChange={(group) => onChange({ group })}
            />,
          )}
          {only(
            ["pattern", "calendar"],
            <Pick
              label={t("value")}
              value={String(Math.min(view.patternOf, Math.max(0, view.codes.length - 1)))}
              options={names}
              onChange={(n) => onChange({ patternOf: Number(n) })}
            />,
          )}
          <Pick
            label={t("days")}
            value={view.filter}
            options={options.filters}
            onChange={(filter) => onChange({ filter })}
          />
        </div>
      </div>
    </details>
  );
}
