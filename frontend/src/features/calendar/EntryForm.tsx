// The form for an entry of the calendar: a new one, or one of the person's own to change. The server checks it
// (a title and a day; the end after the start) and says what is missing.
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import type { EntryIn, Item, Week } from "./api";
import { messages } from "./messages";

const t = translator(messages);

/** What the form starts with: an entry to change, or a day (and a time, from a click on a free time). */
export interface Draft {
  editing: Item | null;
  day: string;
  start: string;
  end: string;
}

export function EntryForm({
  week,
  draft,
  busy,
  onSave,
  onCancel,
}: {
  week: Week;
  draft: Draft;
  busy: boolean;
  onSave: (body: EntryIn, editing: Item | null) => void;
  onCancel: () => void;
}) {
  const id = useId();
  const editing = draft.editing;
  const [values, setValues] = useState<EntryIn>({
    title: editing?.title ?? "",
    kind: editing?.kind ?? week.kinds[0]?.key ?? "other",
    day: editing?.entry_day ?? draft.day,
    start: editing?.start ?? draft.start,
    end: editing?.end ?? draft.end,
    weekly: editing?.weekly ?? false,
    note: editing?.note ?? "",
  });
  const set = <K extends keyof EntryIn>(key: K, value: EntryIn[K]) =>
    setValues((before) => ({ ...before, [key]: value }));
  return (
    <form
      className="plan-add"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values, editing);
      }}
    >
      <div className="entry-grid">
        <p>
          <label htmlFor={`${id}-title`}>{t("what")}</label>
          <input
            type="text"
            id={`${id}-title`}
            maxLength={200}
            required
            placeholder={t("whatExample")}
            value={values.title}
            onChange={(event) => set("title", event.target.value)}
          />
        </p>
        <p>
          <label htmlFor={`${id}-kind`}>{t("kind")}</label>
          <select id={`${id}-kind`} value={values.kind} onChange={(event) => set("kind", event.target.value)}>
            {week.kinds.map((kind) => (
              <option key={kind.key} value={kind.key}>
                {kind.label}
              </option>
            ))}
          </select>
        </p>
        <p>
          <label htmlFor={`${id}-day`}>{t("day")}</label>
          <input
            type="date"
            id={`${id}-day`}
            required
            value={values.day}
            onChange={(event) => set("day", event.target.value)}
          />
        </p>
        <p>
          <label htmlFor={`${id}-start`}>{t("time")}</label>
          <span className="time-span">
            <input
              type="time"
              id={`${id}-start`}
              aria-label={t("from")}
              value={values.start}
              onChange={(event) => set("start", event.target.value)}
            />{" "}
            –{" "}
            <input
              type="time"
              aria-label={t("to")}
              value={values.end}
              onChange={(event) => set("end", event.target.value)}
            />
          </span>
        </p>
      </div>
      <p>
        <input
          type="checkbox"
          id={`${id}-weekly`}
          checked={values.weekly}
          onChange={(event) => set("weekly", event.target.checked)}
        />{" "}
        <label htmlFor={`${id}-weekly`} className="inline-label">
          {t("weekly")}
        </label>
      </p>
      <p>
        <label htmlFor={`${id}-note`}>{t("note")}</label>
        <input
          type="text"
          id={`${id}-note`}
          maxLength={1000}
          value={values.note}
          onChange={(event) => set("note", event.target.value)}
        />
      </p>
      <button type="submit" disabled={busy}>
        {editing ? t("save") : t("enter")}
      </button>{" "}
      {editing && (
        <button type="button" className="button-secondary" onClick={onCancel}>
          {t("cancel")}
        </button>
      )}
    </form>
  );
}
