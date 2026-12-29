// Fields the forms for a new task share: the days of the week, and "from … for how many days".
import { translator } from "../../app/i18n";
import type { CarePlan } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function Weekdays({
  plan,
  chosen,
  onChange,
}: {
  plan: CarePlan;
  chosen: number[];
  onChange: (days: number[]) => void;
}) {
  return (
    <fieldset>
      <legend>{t("onDays")}</legend>
      {plan.weekdays.map((day) => (
        <span key={day.key}>
          <label className="inline-label">
            <input
              type="checkbox"
              checked={chosen.includes(day.key)}
              onChange={(event) =>
                onChange(event.target.checked ? [...chosen, day.key] : chosen.filter((n) => n !== day.key))
              }
            />{" "}
            {day.label}
          </label>{" "}
        </span>
      ))}
    </fieldset>
  );
}

export interface Span {
  start: string;
  days: string;
}

export function FromFor({
  span,
  onChange,
  optional = true,
}: {
  span: Span;
  onChange: (span: Span) => void;
  optional?: boolean;
}) {
  return (
    <>
      <p>
        <label>
          {t("from")}
          <input
            type="date"
            value={span.start}
            onChange={(event) => onChange({ ...span, start: event.target.value })}
          />
        </label>
      </p>
      <p>
        <label>
          {optional ? t("daysOptional") : t("days")}
          <input
            type="number"
            min={1}
            max={365}
            value={span.days}
            onChange={(event) => onChange({ ...span, days: event.target.value })}
          />
        </label>
      </p>
    </>
  );
}

/** One of the forms, folded: its name and what it is for. */
export function Fold({ name, hint, children }: { name: string; hint: string; children: React.ReactNode }) {
  return (
    <details className="diary-card">
      <summary>
        <span className="h2-like">{name}</span> <span className="muted small">{hint}</span>
      </summary>
      {children}
    </details>
  );
}
