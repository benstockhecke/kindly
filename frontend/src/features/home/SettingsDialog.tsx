// The settings of one widget (⚙): what its kind lets the person choose, and, for touch screens where the arrows
// do not fit the bar, position and size as buttons (WCAG 2.5.7). The server checks every value when it stores.

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useEffect, useId, useRef, useState } from "react";
import { translator } from "../../app/i18n";
import { type Choice, type Options, START_KEY, saveSettings, type Widget } from "./api";
import { courseMessages } from "./courseMessages";
import { EntryChooser } from "./EntryChooser";
import { AdviceFields, BoardFields, CalendarFields, TasksFields, WeatherFields } from "./GlanceFields";
import type { Step } from "./layout";
import { messages } from "./messages";

const t = translator(messages);
const tc = translator(courseMessages);
type Values = Record<string, unknown>;
type Group = { label: string; choices: Choice[] };

interface FieldsProps {
  type: string;
  values: Values;
  options: Options;
  set: (key: string, value: unknown) => void;
}

function Select(props: {
  label: string;
  value: unknown;
  choices?: Choice[];
  groups?: Group[];
  empty?: boolean;
  onChange: (value: string) => void;
}) {
  const id = useId();
  const option = (choice: Choice) => (
    <option key={choice.value} value={choice.value}>
      {choice.label}
    </option>
  );
  return (
    <p>
      <label htmlFor={id}>{props.label}</label>
      <select id={id} value={String(props.value ?? "")} onChange={(event) => props.onChange(event.target.value)}>
        {props.empty && <option value="">–</option>}
        {props.choices?.map(option)}
        {props.groups?.map((group) => (
          <optgroup key={group.label} label={group.label}>
            {group.choices.map(option)}
          </optgroup>
        ))}
      </select>
    </p>
  );
}

/** Up to three fields of the quick entry of acute complaints (request, 2026-12-12; a fourth waits until one is off. */
function IllnessFields({
  choices,
  chosen,
  onChange,
}: {
  choices: readonly Choice[];
  chosen: readonly string[];
  onChange: (fields: string[]) => void;
}) {
  const full = chosen.length >= 3;
  return (
    <fieldset className="entry-chooser">
      <legend>{t("sIllnessFields")}</legend>
      <p className="muted small">{t("sIllnessFieldsHint")}</p>
      {choices.map((choice) => {
        const on = chosen.includes(choice.value);
        return (
          <label key={choice.value} className="entry-choice">
            <input
              type="checkbox"
              checked={on}
              disabled={!on && full}
              onChange={() => onChange(on ? chosen.filter((f) => f !== choice.value) : [...chosen, choice.value])}
            />{" "}
            {choice.label}
          </label>
        );
      })}
    </fieldset>
  );
}

function Check({ label, checked, onChange }: { label: string; checked: boolean; onChange: (on: boolean) => void }) {
  return (
    <label className="check">
      <input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} /> {label}
    </label>
  );
}

const numbers = (values: readonly number[], label: (n: number) => string): Choice[] =>
  values.map((n) => ({ value: String(n), label: label(n) }));
const days = (n: number) => t("sDays", { n });
const COUNTS = numbers([1, 2, 3, 4, 5, 6], String);

function ChartFields({ values, options, set }: FieldsProps) {
  const codes = (values.codes as string[] | undefined) ?? [];
  const ma = (values.ma as number[] | undefined) ?? [];
  const number = (key: string) => (value: string) => set(key, Number(value));
  return (
    <>
      <Select label={t("sKind")} value={values.kind} choices={options.chart_kinds} onChange={(v) => set("kind", v)} />
      {[0, 1, 2, 3].map((slot) => (
        <Select
          key={slot}
          label={t("sValueN", { n: slot + 1 })}
          value={codes[slot] ?? ""}
          groups={options.features}
          empty
          onChange={(code) => {
            const next = [0, 1, 2, 3].map((i) => (i === slot ? code : (codes[i] ?? "")));
            set("codes", next.filter(Boolean));
          }}
        />
      ))}
      <p className="note">{t("sXY")}</p>
      <div className="editor-grid">
        <Select
          label={t("sPeriod")}
          value={values.days}
          choices={numbers(options.periods, days)}
          onChange={number("days")}
        />
        <Select
          label={t("sSmoothing")}
          value={values.smooth}
          choices={numbers(options.smoothing, (n) => (n === 1 ? t("sSmoothOff") : days(n)))}
          onChange={number("smooth")}
        />
        <Select label={t("sGroup")} value={values.group} choices={options.groups} onChange={(v) => set("group", v)} />
        <p>
          <Check label={t("sSums")} checked={values.sums === true} onChange={(on) => set("sums", on)} />
        </p>
        <Select label={t("sLag")} value={values.lag} choices={numbers([0, 1, 2, 3], days)} onChange={number("lag")} />
      </div>
      <fieldset className="layers">
        <legend>{t("sLayers")}</legend>
        <p className="layers-row">
          <span className="layers-label">{t("sMovingAverages")}</span>
          {options.ma_windows.map((n) => (
            <Check
              key={n}
              label={days(n)}
              checked={ma.includes(n)}
              onChange={(on) => set("ma", on ? [...ma, n] : ma.filter((m) => m !== n))}
            />
          ))}
        </p>
        <p className="layers-row">
          <Check label={t("sTrendLine")} checked={values.trend === true} onChange={(on) => set("trend", on)} />
          <Check label={t("sTrendCurve")} checked={values.curve === true} onChange={(on) => set("curve", on)} />
        </p>
      </fieldset>
    </>
  );
}

function Fields(props: FieldsProps): ReactNode {
  const { type, values, options, set } = props;
  const text = (key: string) => (value: string) => set(key, value);
  const number = (key: string) => (value: string) => set(key, Number(value));
  switch (type) {
    case "value":
      return (
        <>
          <Select label={t("sValue")} value={values.code} choices={options.concepts} onChange={text("code")} />
          <Select
            label={t("sSmallChart")}
            value={values.days}
            choices={numbers(options.periods, days)}
            onChange={number("days")}
          />
        </>
      );
    case "chart":
      return <ChartFields {...props} />;
    case "board_chart":
      if (options.board_charts.length === 0) return <p>{t("sNoBoardChart")}</p>;
      return (
        <Select
          label={t("sChart")}
          value={`${values.board}:${values.chart}`}
          choices={options.board_charts}
          onChange={(chosen) => {
            const [board, ...chart] = chosen.split(":");
            set("board", Number(board));
            set("chart", chart.join(":"));
          }}
        />
      );
    case "connections":
    case "patterns":
      return <Select label={t("sHowMany")} value={values.count} choices={COUNTS} onChange={number("count")} />;
    case "trends":
      return (
        <>
          <Select
            label={t("sWhichTrends")}
            value={values.source}
            choices={[
              { value: "striking", label: t("sStriking") },
              { value: "mine", label: t("sWatched") },
            ]}
            onChange={text("source")}
          />
          <Select label={t("sHowMany")} value={values.count} choices={COUNTS} onChange={number("count")} />
        </>
      );
    case "checkin":
      return (
        <>
          <Select label={t("sWhichSlider")} value={values.scale} choices={options.scales} onChange={text("scale")} />
          <Select
            label={tc("sCourse")}
            value={values.course ?? "none"}
            choices={[
              { value: "none", label: tc("sNone") },
              { value: "table", label: tc("sTable") },
              { value: "chart", label: tc("sChart") },
            ]}
            onChange={text("course")}
          />
          <Check label={tc("sNote")} checked={values.note === true} onChange={(on) => set("note", on)} />
        </>
      );
    case "hrv":
      if (options.normal.length === 0) return <p>{t("sNoNormal")}</p>;
      return <Select label={t("sValue")} value={values.code} choices={options.normal} onChange={text("code")} />;
    case "analysis":
      if (options.runs.length === 0) return <p>{t("sNoRuns")}</p>;
      return <Select label={t("sAnalysis")} value={values.run} choices={options.runs} onChange={number("run")} />;
    case "quick_entry":
      return (
        <>
          <EntryChooser groups={options.entries} value={values.entry as string | undefined} onChange={text("entry")} />
          {values.entry === "illness" && (
            <IllnessFields
              choices={options.illness_fields}
              chosen={(values.fields as string[] | undefined) ?? []}
              onChange={(fields) => set("fields", fields)}
            />
          )}
        </>
      );
    case "advice":
      return <AdviceFields {...props} />;
    case "assistant_board":
      return <BoardFields {...props} />;
    case "tasks":
      return <TasksFields {...props} />;
    case "weather":
      return <WeatherFields {...props} />;
    case "calendar":
      return <CalendarFields {...props} />;
    default:
      return <p>{t("noSettings")}</p>;
  }
}

const MOVES: readonly [Step, string, "dirUp" | "dirDown" | "dirLeft" | "dirRight"][] = [
  ["up", "↑", "dirUp"],
  ["down", "↓", "dirDown"],
  ["left", "←", "dirLeft"],
  ["right", "→", "dirRight"],
];
const SIZES: readonly Step[] = ["wider", "narrower", "taller", "shorter"];

interface DialogProps {
  widget: Widget;
  options: Options;
  onStep?: ((how: Step) => void) | undefined; // none on a phone: there the order is set in the panel
  onClose: () => void;
}

export function SettingsDialog({ widget, options, onStep, onClose }: DialogProps) {
  const client = useQueryClient();
  const dialog = useRef<HTMLDialogElement>(null);
  const [values, setValues] = useState<Values>(widget.settings);
  const save = useMutation({
    mutationFn: () => saveSettings(widget.id, values),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: START_KEY });
      onClose();
    },
  });
  useEffect(() => {
    const element = dialog.current;
    if (element && !element.open) element.showModal?.();
  }, []);
  return (
    <dialog className="editor editor--small" ref={dialog} aria-label={t("settings")} onClose={onClose}>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <h2>{widget.title}</h2>
        <Fields
          type={widget.type}
          values={values}
          options={options}
          set={(key, value) => setValues((before) => ({ ...before, [key]: value }))}
        />
        {onStep && (
          <fieldset className="widget-arrange-touch">
            <legend>{t("positionAndSize")}</legend>
            <span className="arrange-row">
              <span className="arrange-label">{t("position")}</span>
              {MOVES.map(([how, sign, name]) => (
                <button key={how} type="button" className="button-secondary button-small" onClick={() => onStep(how)}>
                  {sign} {t(name)}
                </button>
              ))}
            </span>
            <span className="arrange-row">
              <span className="arrange-label">{t("size")}</span>
              {SIZES.map((how) => (
                <button key={how} type="button" className="button-secondary button-small" onClick={() => onStep(how)}>
                  {t(how)}
                </button>
              ))}
            </span>
          </fieldset>
        )}
        {save.isError && (
          <p className="note" role="alert">
            {t("settingsFailed")}
          </p>
        )}
        <div className="editor-buttons">
          <span className="spacer" />
          <button type="button" className="button-secondary" onClick={onClose}>
            {t("cancel")}
          </button>
          <button type="submit" disabled={save.isPending}>
            {t("save")}
          </button>
        </div>
      </form>
    </dialog>
  );
}
