// What the pages of self-care share: the state of a query, what is said when saving failed, the ready-made
// self-experiments, and a row of choices of which one is chosen.
import type { UseQueryResult } from "@tanstack/react-query";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import type { PresetLink } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function State({ query }: { query: UseQueryResult<unknown> }) {
  if (query.isError)
    return (
      <p className="callout callout--problem" role="alert">
        {t("failed")}{" "}
        <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
          {t("retry")}
        </button>
      </p>
    );
  return query.isPending && !query.data ? <p className="muted">{t("loading")}</p> : null;
}

export function NotSaved({ failed }: { failed: boolean }) {
  return failed ? (
    <p className="note" role="alert">
      {t("notSaved")}
    </p>
  ) : null;
}

export function Presets({ presets }: { presets: PresetLink[] }) {
  if (presets.length === 0) return null;
  return (
    <section className="diary-card">
      <h2>{t("tryOut")}</h2>
      <p className="preset-line">
        {presets.map((preset) => (
          <span key={preset.href}>
            <a className="chip" href={preset.href}>
              {preset.label}
            </a>{" "}
          </span>
        ))}
      </p>
      <p className="muted small">{t("compares", { brand: boot().brand })}</p>
    </section>
  );
}

/** One of several, as a row of segments. */
export function Choice<T extends number | string>({
  legend,
  name,
  options,
  value,
  onChange,
}: {
  legend: string;
  name: string;
  options: { value: T; label: string }[];
  value: T | null;
  onChange: (value: T) => void;
}) {
  return (
    <fieldset className="segmented segmented--wrap">
      <legend>{legend}</legend>
      {options.map((option) => (
        <label key={option.value}>
          <input type="radio" name={name} checked={value === option.value} onChange={() => onChange(option.value)} />
          <span>{option.label}</span>
        </label>
      ))}
    </fieldset>
  );
}
