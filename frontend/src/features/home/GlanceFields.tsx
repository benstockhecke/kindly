// The settings of the weather and calendar widgets (ADR-0173): how many days, and what else to show.
import { useId } from "react";
import { translator } from "../../app/i18n";
import type { Options } from "./api";
import { colour } from "./CalendarTimeline";
import { brand } from "./GlanceWidgets";
import { glanceMessages } from "./glanceMessages";

const t = translator(glanceMessages);

interface Props {
  values: Record<string, unknown>;
  options: Options;
  set: (key: string, value: unknown) => void;
}

function Days(props: {
  value: unknown;
  choices: number[];
  onChange: (n: number) => void;
  label?: string;
  plain?: boolean; // numbers as they are, not "n days"
}) {
  const { value, choices, onChange } = props;
  const id = useId();
  return (
    <p>
      <label htmlFor={id}>{props.label ?? t("sDaysShown")}</label>
      <select id={id} value={String(value ?? "")} onChange={(event) => onChange(Number(event.target.value))}>
        {choices.map((n) => (
          <option key={n} value={n}>
            {props.plain ? n : n === 1 ? t("sDay1") : t("sDayN", { n })}
          </option>
        ))}
      </select>
    </p>
  );
}

function Checks(props: {
  legend: string;
  choices: { value: string; label: string }[];
  on: (value: string) => boolean;
  toggle: (value: string) => void;
}) {
  return (
    <fieldset className="entry-chooser">
      <legend>{props.legend}</legend>
      {props.choices.map((choice) => (
        <label key={choice.value} className="entry-choice">
          <input type="checkbox" checked={props.on(choice.value)} onChange={() => props.toggle(choice.value)} />{" "}
          {choice.label}
        </label>
      ))}
    </fieldset>
  );
}

const toggled = (list: string[], value: string) =>
  list.includes(value) ? list.filter((v) => v !== value) : [...list, value];

export function WeatherFields({ values, set }: Props) {
  const show = (values.show as string[] | undefined) ?? [];
  return (
    <>
      <Days value={values.days} choices={[1, 3, 7]} onChange={(n) => set("days", n)} />
      <Checks
        legend={t("sShow")}
        choices={[
          { value: "rain", label: t("sRain") },
          { value: "wind", label: t("sWind") },
          { value: "uv", label: t("sUv") },
          { value: "sun", label: t("sSun") },
        ]}
        on={(v) => show.includes(v)}
        toggle={(v) => set("show", toggled(show, v))}
      />
    </>
  );
}

const PALETTE = ["own", "c0", "c1", "c2", "c3", "c4", "c5", "c6", "c7"] as const;

/** Which calendars show, each with a colour of the person's choice (request, 2026-12-18. */
export function CalendarFields({ values, options, set }: Props) {
  const skip = (values.skip as string[] | undefined) ?? [];
  const colours = (values.colours as Record<string, string> | undefined) ?? {};
  const own = "own";
  const choices = [{ value: own, label: t("sOwn", brand()) }, ...options.calendars];
  const paint = (key: string, value: string) => {
    const next = { ...colours };
    if (value) next[key] = value;
    else delete next[key];
    set("colours", next);
  };
  return (
    <>
      <Days value={values.days} choices={[1, 2, 3, 7]} onChange={(n) => set("days", n)} />
      <ViewChoice value={String(values.view ?? "list")} onChange={(v) => set("view", v)} />
      <fieldset className="entry-chooser cal-choices">
        <legend>{t("sCalendars")}</legend>
        <p className="muted small">{t("sCalendarsHelp")}</p>
        {choices.map((choice) => {
          const on = choice.value === own ? values.own !== false : !skip.includes(choice.value);
          return (
            <div key={choice.value} className="cal-choice">
              <label className="entry-choice">
                <input
                  type="checkbox"
                  checked={on}
                  onChange={() =>
                    choice.value === own ? set("own", values.own === false) : set("skip", toggled(skip, choice.value))
                  }
                />{" "}
                <span className={`cal-swatch ${colour(choice.value, colours)}`} aria-hidden="true" /> {choice.label}
              </label>
              <select
                aria-label={t("sColourOf", { name: choice.label })}
                value={colours[choice.value] ?? ""}
                onChange={(event) => paint(choice.value, event.target.value)}
              >
                <option value="">{t("cAuto")}</option>
                {PALETTE.map((p) => (
                  <option key={p} value={p}>
                    {p === "own" ? t("cOwn", brand()) : t(p)}
                  </option>
                ))}
              </select>
            </div>
          );
        })}
      </fieldset>
      {options.calendars.length === 0 && <p className="muted small">{t("sNoCalendars")}</p>}
    </>
  );
}

/** The recommendations: one horizon per widget (request, 2026-12-13; for another one, another widget. */
/** Every how many hours the assistant looks at its widget; 24: only with the morning analysis (request, 2026-12-17. */
export function BoardFields({ values, set }: Props) {
  const id = useId();
  return (
    <>
      <p>
        <label htmlFor={id}>{t("sRenew")}</label>
        <select
          id={id}
          value={String(values.renew ?? 24)}
          onChange={(event) => set("renew", Number(event.target.value))}
        >
          {[1, 2, 3, 6, 12, 24].map((n) => (
            <option key={n} value={n}>
              {n === 24 ? t("renewMorning") : n === 1 ? t("renew1") : t("renewN", { n })}
            </option>
          ))}
        </select>
      </p>
      <p className="muted small">{t("sRenewHint")}</p>
    </>
  );
}

export function AdviceFields({ values, set }: Props) {
  const id = useId();
  return (
    <>
      <p>
        <label htmlFor={id}>{t("sHorizon")}</label>
        <select
          id={id}
          value={String(values.horizon ?? "today")}
          onChange={(event) => set("horizon", event.target.value)}
        >
          <option value="today">{t("hToday")}</option>
          <option value="week">{t("hWeek")}</option>
          <option value="general">{t("hGeneral")}</option>
        </select>
      </p>
      <p className="muted small">{t("sHorizonHint")}</p>
    </>
  );
}

function ViewChoice({ value, onChange }: { value: string; onChange: (view: string) => void }) {
  const id = useId();
  return (
    <p>
      <label htmlFor={id}>{t("sView")}</label>
      <select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="list">{t("sViewList")}</option>
        <option value="timeline">{t("sViewTimeline")}</option>
      </select>
    </p>
  );
}

/** Which space or project (ADR-0177); only from there kindly keeps the titles. */
export function TasksFields({ values, options, set }: Props) {
  const id = useId();
  if (options.task_places.length === 0) return <p>{t("sNoPlaces")}</p>;
  return (
    <>
      <p>
        <label htmlFor={`${id}-place`}>{t("sPlace")}</label>
        <select
          id={`${id}-place`}
          value={String(values.place ?? "")}
          onChange={(event) => set("place", event.target.value)}
        >
          {options.task_places.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
      </p>
      <Days value={values.count} choices={[3, 6, 10, 15]} onChange={(n) => set("count", n)} label={t("sCount")} plain />
      <p className="muted small">{t("sTitlesNote", brand())}</p>
    </>
  );
}
