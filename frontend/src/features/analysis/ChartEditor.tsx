// The editor of one chart on a tab of the workspace: its kind, its values and how they are taken, the layers over
// a line, and how wide it is. It only collects the choices; the server checks them (analysis/boards.py: clean).
// Never two y-axes: several values get their own panels or one common scale.
import { type FormEvent, useId, useState } from "react";
import { translator } from "../../app/i18n";
import { Modal } from "../../ui/Modal";
import { type ChartSettings, type Choices, nextId, type Value } from "./boards";
import { messages } from "./messages";

const t = translator(messages);
const SINGLE = ["scatter", "pattern", "calendar"]; // kinds that show one value
const MOST_AVERAGES = 2;
const LAGS = ["lag0", "lag1", "lag2", "lag3"] as const;
const WIDTHS = ["narrow", "medium", "full"] as const;

function ValueRow(props: {
  value: Value;
  choices: Choices;
  label: string;
  onChange: (value: Value) => void;
  onRemove?: () => void;
}) {
  const { value, choices } = props;
  const areas = [...new Set(choices.values.map((known) => known.area))];
  return (
    <div className="value-row">
      <select
        aria-label={props.label}
        value={value.f}
        onChange={(event) => props.onChange({ ...value, f: event.target.value })}
      >
        {areas.map((area) => (
          <optgroup key={area} label={area}>
            {choices.values
              .filter((known) => known.area === area)
              .map((known) => (
                <option key={known.code} value={known.code}>
                  {known.name}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
      <select
        aria-label={`${t("howTaken")}: ${props.label}`}
        value={value.t}
        onChange={(event) => props.onChange({ ...value, t: event.target.value })}
      >
        {Object.entries(choices.transforms).map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
      {props.onRemove && (
        <button
          type="button"
          className="icon-button"
          aria-label={`${t("remove")}: ${props.label}`}
          title={t("remove")}
          onClick={props.onRemove}
        >
          ×
        </button>
      )}
    </div>
  );
}

function Choice(props: {
  label: string;
  value: string;
  options: Record<string, string>;
  onChange: (value: string) => void;
}) {
  const id = useId();
  return (
    <p>
      <label htmlFor={id}>{props.label}</label>
      <select id={id} value={props.value} onChange={(event) => props.onChange(event.target.value)}>
        {Object.entries(props.options).map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
    </p>
  );
}

/** A new chart as the editor opens it: the first value over time. */
export function blankChart(choices: Choices): ChartSettings {
  const first = choices.values[0]?.code ?? "";
  return {
    id: "",
    type: "line",
    title: "",
    values: [{ f: first, t: "none" }],
    x: { f: first, t: "none" },
    mark: "line",
    scale: "own",
    group: "period",
    filter: "all",
    lag: 0,
    width: 1,
  };
}

export function ChartEditor(props: {
  chart: ChartSettings | null; // null: a new one
  charts: ChartSettings[];
  choices: Choices;
  onSave: (chart: ChartSettings) => void;
  onDelete: () => void;
  onClose: () => void;
}) {
  const { choices } = props;
  const id = useId();
  const [chart, setChart] = useState<ChartSettings>(() => props.chart ?? blankChart(choices));
  const first = choices.values[0]?.code ?? "";
  const set = (change: Partial<ChartSettings>) => setChart((before) => ({ ...before, ...change }));
  const single = SINGLE.includes(chart.type);
  const values = single ? chart.values.slice(0, 1) : chart.values;
  const x = chart.x ?? { f: first, t: "none" };
  const averages = chart.ma ?? [];
  const is = (...kinds: string[]) => kinds.includes(chart.type);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    props.onSave({
      id: props.chart?.id ?? nextId(props.charts),
      type: chart.type,
      title: (chart.title ?? "").trim(),
      values,
      x,
      lag: chart.lag ?? 0,
      mark: chart.mark ?? "line",
      scale: chart.scale ?? "own",
      group: chart.group ?? "period",
      res: chart.res ?? "day",
      ma: averages,
      trend: Boolean(chart.trend),
      curve: Boolean(chart.curve),
      filter: chart.filter ?? "all",
      width: chart.width ?? 1,
      sums: Boolean(chart.sums),
    });
  };
  // at most two moving averages: a third replaces the older choice
  const toggleAverage = (days: number) =>
    set({
      ma: averages.includes(days)
        ? averages.filter((other) => other !== days)
        : [...averages, days].slice(-MOST_AVERAGES),
    });
  return (
    <Modal className="editor" labelledBy={`${id}-title`} onClose={props.onClose}>
      <form onSubmit={submit}>
        <h2 id={`${id}-title`}>{props.chart ? t("editChart") : t("newChart")}</h2>
        <fieldset className="segmented">
          <legend>{t("kind")}</legend>
          {Object.entries(choices.types).map(([key, text]) => (
            <label key={key}>
              <input type="radio" name="type" checked={chart.type === key} onChange={() => set({ type: key })} />
              <span>{text}</span>
            </label>
          ))}
        </fieldset>
        <p>
          <label htmlFor={`${id}-name`}>{t("titleOptional")}</label>
          <input
            id={`${id}-name`}
            type="text"
            maxLength={80}
            value={chart.title ?? ""}
            onChange={(event) => set({ title: event.target.value })}
          />
        </p>
        {is("scatter") && (
          <div>
            <p className="editor-label">{t("xAxis")}</p>
            <ValueRow value={x} choices={choices} label={t("xAxis")} onChange={(value) => set({ x: value })} />
            <p>
              <label htmlFor={`${id}-lag`}>{t("yMeasured")}</label>
              <select
                id={`${id}-lag`}
                value={chart.lag ?? 0}
                onChange={(event) => set({ lag: Number(event.target.value) })}
              >
                {LAGS.map((key, days) => (
                  <option key={key} value={days}>
                    {t(key)}
                  </option>
                ))}
              </select>
            </p>
          </div>
        )}
        <div>
          <p className="editor-label">{is("scatter") ? "Y" : t("values")}</p>
          {values.map((value, n) => (
            <ValueRow
              // biome-ignore lint/suspicious/noArrayIndexKey: the same value may stand in two rows
              key={n}
              value={value}
              choices={choices}
              label={`${is("scatter") ? "Y" : t("value")} ${values.length > 1 ? n + 1 : ""}`.trim()}
              onChange={(next) => set({ values: values.map((other, k) => (k === n ? next : other)) })}
              {...(n > 0 ? { onRemove: () => set({ values: values.filter((_other, k) => k !== n) }) } : {})}
            />
          ))}
          {!single && values.length < choices.limits.values && (
            <button
              type="button"
              className="link-button"
              onClick={() => set({ values: [...values, { f: first, t: "none" }] })}
            >
              + {t("value")}
            </button>
          )}
        </div>
        {is("line") && (
          <fieldset className="layers">
            <legend>{t("layers")}</legend>
            <p className="layers-row">
              <span className="layers-label">{t("movingTwo")}</span>
              <span className="chips">
                {choices.ma_windows.map((days) => (
                  <label key={days} className="chip chip--check">
                    <input type="checkbox" checked={averages.includes(days)} onChange={() => toggleAverage(days)} />
                    <span>{t("nDays", { n: days })}</span>
                  </label>
                ))}
              </span>
            </p>
            <p className="layers-row">
              <label className="check">
                <input
                  type="checkbox"
                  checked={Boolean(chart.trend)}
                  onChange={(event) => set({ trend: event.target.checked })}
                />{" "}
                {t("trendLineLayer")}
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={Boolean(chart.curve)}
                  onChange={(event) => set({ curve: event.target.checked })}
                />{" "}
                {t("trendCurve")}
              </label>
            </p>
          </fieldset>
        )}
        <div className="editor-grid">
          {is("line") && (
            <Choice
              label={t("shownAs")}
              value={chart.mark ?? "line"}
              options={choices.marks}
              onChange={(mark) => set({ mark })}
            />
          )}
          {is("line") && (
            <Choice
              label={t("scale")}
              value={chart.scale ?? "own"}
              options={choices.scales}
              onChange={(scale) => set({ scale })}
            />
          )}
          {is("line") && (
            <Choice
              label={t("resolution")}
              value={chart.res ?? "day"}
              options={choices.resolutions}
              onChange={(res) => set({ res })}
            />
          )}
          {is("table", "box") && (
            <Choice
              label={t("rows")}
              value={chart.group ?? "period"}
              options={choices.groups}
              onChange={(group) => set({ group })}
            />
          )}
          {is("table") && (
            <p>
              <label className="check">
                <input
                  type="checkbox"
                  checked={Boolean(chart.sums)}
                  onChange={(event) => set({ sums: event.target.checked })}
                />{" "}
                {t("sums")}
              </label>
            </p>
          )}
          <Choice
            label={t("days")}
            value={chart.filter ?? "all"}
            options={choices.filters}
            onChange={(filter) => set({ filter })}
          />
          <Choice
            label={t("width")}
            value={String(chart.width ?? 1)}
            options={Object.fromEntries(WIDTHS.map((key, n) => [String(n + 1), t(key)]))}
            onChange={(width) => set({ width: Number(width) })}
          />
        </div>
        <div className="editor-buttons">
          {props.chart && (
            <button type="button" className="danger" onClick={props.onDelete}>
              {t("deleteChart")}
            </button>
          )}
          <span className="spacer" />
          <button type="button" className="button-secondary" onClick={props.onClose}>
            {t("cancel")}
          </button>
          <button type="submit">{t("save")}</button>
        </div>
      </form>
    </Modal>
  );
}
