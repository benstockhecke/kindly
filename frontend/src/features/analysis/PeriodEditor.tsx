// The editor of one period of a tab: a quick choice ("last 90 days"), one of the named periods (ADR-0028), or own
// dates. With several periods each has its colour in every chart, to compare them.
import { type FormEvent, useId, useState } from "react";
import { translator } from "../../app/i18n";
import { Modal } from "../../ui/Modal";
import type { Choices, Named, Period } from "./boards";
import { messages } from "./messages";

const t = translator(messages);
const OWN = "own";
const named = (period: Named) => `named:${period.key}`;

export function PeriodEditor(props: {
  period: Period | null; // null: a new one
  shown: { start: string; end: string } | undefined; // the days it covers now
  choices: Choices;
  named: Named[];
  removable: boolean;
  onSave: (period: Period) => void;
  onDelete: () => void;
  onClose: () => void;
}) {
  const id = useId();
  const period = props.period ?? { preset: "365" };
  const same = props.named.find(
    (other) => period.name && other.name === period.name && other.start === period.start && other.end === period.end,
  );
  const [choice, setChoice] = useState(period.preset || (same ? named(same) : OWN));
  const [start, setStart] = useState(period.start || props.shown?.start || "");
  const [end, setEnd] = useState(period.end || props.shown?.end || "");
  const options: [string, string][] = [
    ...Object.entries(props.choices.presets),
    ...props.named.map((other): [string, string] => [named(other), other.name]),
    [OWN, t("ownPeriod")],
  ];
  const submit = (event: FormEvent) => {
    event.preventDefault();
    const kept = props.named.find((other) => named(other) === choice);
    if (choice === OWN) {
      if (start && end) props.onSave({ start, end });
    } else if (kept) props.onSave({ start: kept.start, end: kept.end, name: kept.name });
    else props.onSave({ preset: choice });
  };
  return (
    <Modal className="editor editor--small" labelledBy={`${id}-title`} onClose={props.onClose}>
      <form onSubmit={submit}>
        <h2 id={`${id}-title`}>{t("period")}</h2>
        <fieldset className="presets">
          <legend className="visually-hidden">{t("period")}</legend>
          {options.map(([key, text]) => (
            <label key={key} className="preset">
              <input type="radio" name="preset" checked={choice === key} onChange={() => setChoice(key)} /> {text}
            </label>
          ))}
        </fieldset>
        <div className="editor-grid">
          <p>
            <label htmlFor={`${id}-start`}>{t("from")}</label>
            <input
              id={`${id}-start`}
              type="date"
              value={start}
              disabled={choice !== OWN}
              onChange={(event) => setStart(event.target.value)}
            />
          </p>
          <p>
            <label htmlFor={`${id}-end`}>{t("to")}</label>
            <input
              id={`${id}-end`}
              type="date"
              value={end}
              disabled={choice !== OWN}
              onChange={(event) => setEnd(event.target.value)}
            />
          </p>
        </div>
        <div className="editor-buttons">
          {props.removable && (
            <button type="button" className="danger" onClick={props.onDelete}>
              {t("remove")}
            </button>
          )}
          <span className="spacer" />
          <button type="button" className="button-secondary" onClick={props.onClose}>
            {t("cancel")}
          </button>
          <button type="submit">{t("apply")}</button>
        </div>
      </form>
    </Modal>
  );
}
