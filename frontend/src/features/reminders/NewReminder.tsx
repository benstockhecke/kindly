// A new reminder: what it is about (a check-in for the diary, or an own text, which is stored encrypted), up to
// three times a day, the weekdays (none: every day), and whether an email comes too (it never says what about).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { translator } from "../../app/i18n";
import { Said } from "../../ui/Said";
import { addReminder, REMINDERS_KEY, type Reminders } from "./api";
import { messages } from "./messages";

const t = translator(messages);
const FIRST = ["20:00", "", ""];

export function NewReminder({ found }: { found: Reminders }) {
  const client = useQueryClient();
  const id = useId();
  const [kind, setKind] = useState(found.kinds[0]?.key ?? "own");
  const [title, setTitle] = useState("");
  const [times, setTimes] = useState(FIRST);
  const [weekdays, setWeekdays] = useState<number[]>([]);
  const [email, setEmail] = useState(false);
  const save = useMutation({
    mutationFn: () => addReminder({ kind, title, times: times.filter(Boolean), weekdays, email }),
    onSuccess: (outcome) => {
      if (!outcome.saved) return;
      setTitle("");
      setTimes(FIRST);
      setWeekdays([]);
      setEmail(false);
      return client.invalidateQueries({ queryKey: REMINDERS_KEY });
    },
  });
  return (
    <details className="diary-card" open={found.rows.length === 0 || undefined}>
      <summary>
        <span className="h2-like">{t("newReminder")}</span>
      </summary>
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <p>
          <label htmlFor={`${id}-kind`}>{t("what")}</label>
          <select id={`${id}-kind`} value={kind} onChange={(event) => setKind(event.target.value)}>
            {found.kinds.map((choice) => (
              <option key={choice.key} value={choice.key}>
                {choice.label}
              </option>
            ))}
          </select>
        </p>
        <p>
          <label htmlFor={`${id}-title`}>{t("text")}</label>
          <input
            type="text"
            id={`${id}-title`}
            maxLength={120}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
          />
        </p>
        <fieldset>
          <legend>{t("times")}</legend>
          <span className="time-span">
            {times.map((time, n) => (
              <input
                // biome-ignore lint/suspicious/noArrayIndexKey: three fixed slots
                key={n}
                type="time"
                aria-label={t("timeN", { n: n + 1 })}
                value={time}
                onChange={(event) => setTimes((before) => before.map((v, i) => (i === n ? event.target.value : v)))}
              />
            ))}
          </span>
        </fieldset>
        <fieldset>
          <legend>{t("onDays")}</legend>
          {found.weekdays.map((weekday) => (
            <label key={weekday.day} className="inline-label">
              <input
                type="checkbox"
                checked={weekdays.includes(weekday.day)}
                onChange={(event) =>
                  setWeekdays((before) =>
                    event.target.checked ? [...before, weekday.day] : before.filter((d) => d !== weekday.day),
                  )
                }
              />{" "}
              {weekday.label}{" "}
            </label>
          ))}
        </fieldset>
        <p>
          <input
            type="checkbox"
            id={`${id}-email`}
            checked={email}
            onChange={(event) => setEmail(event.target.checked)}
          />{" "}
          <label htmlFor={`${id}-email`} className="inline-label">
            {t("emailToo")}
          </label>
        </p>
        <Said outcome={save.data} />
        {save.isError && (
          <p className="note" role="alert">
            {t("notSaved")}
          </p>
        )}
        <button type="submit" disabled={save.isPending}>
          {t("set")}
        </button>
      </form>
    </details>
  );
}
