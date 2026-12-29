// A training plan of the person's own: exercises with sets, repetitions and weight (named as in Hevy, so that it
// can become a routine there), the days, and whether kindly may adapt the amount week by week (ADR-0136).
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import type { CarePlan, PlanTaskIn } from "./api";
import { Fold, FromFor, Weekdays } from "./fields";
import { messages } from "./messages";

const t = translator(messages);
const ROWS = 6;
const empty = () => Array.from({ length: ROWS }, () => ({ name: "", sets: "3", reps: "", weight: "" }));
type Row = ReturnType<typeof empty>[number];

export function TrainingForm({
  plan,
  add,
  busy,
}: {
  plan: CarePlan;
  add: (body: Partial<PlanTaskIn> & Pick<PlanTaskIn, "kind">) => void;
  busy: boolean;
}) {
  const [title, setTitle] = useState("");
  const [rows, setRows] = useState(empty);
  const [weekdays, setWeekdays] = useState<number[]>([]);
  const [adapt, setAdapt] = useState(false);
  const [low, setLow] = useState("80");
  const [high, setHigh] = useState("120");
  const [time, setTime] = useState("17:00");
  const [span, setSpan] = useState({ start: plan.today, days: "" });
  const [note, setNote] = useState("");
  const cell = (n: number, key: keyof Row, label: string, more: React.InputHTMLAttributes<HTMLInputElement>) => (
    <td>
      <input
        aria-label={label}
        value={rows[n]?.[key] ?? ""}
        onChange={(event) =>
          setRows((before) => before.map((row, at) => (at === n ? { ...row, [key]: event.target.value } : row)))
        }
        {...more}
      />
    </td>
  );
  return (
    <Fold name={t("training")} hint={t("trainingHint")}>
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          add({
            kind: "training",
            title,
            note,
            weekdays,
            times: [time],
            exercises: rows.filter((row) => row.name.trim()),
            adapt,
            adapt_low: low,
            adapt_high: high,
            ...span,
          });
        }}
      >
        <p>
          <label>
            {t("planName")}
            <input
              type="text"
              maxLength={200}
              required
              placeholder={t("planNameExample")}
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          </label>
        </p>
        <table className="exercise-rows">
          <thead>
            <tr>
              <th scope="col">{t("exerciseHevy")}</th>
              <th scope="col">{t("sets")}</th>
              <th scope="col">{t("reps")}</th>
              <th scope="col">{t("kg")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((_, n) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: six fixed rows
              <tr key={n}>
                {cell(n, "name", t("exercise"), { type: "text", maxLength: 80 })}
                {cell(n, "sets", t("sets"), { type: "number", min: 1, max: 10 })}
                {cell(n, "reps", t("reps"), { type: "number", min: 1, max: 100 })}
                {cell(n, "weight", t("kg"), { type: "text", inputMode: "decimal" })}
              </tr>
            ))}
          </tbody>
        </table>
        <Weekdays plan={plan} chosen={weekdays} onChange={setWeekdays} />
        {plan.adapt_allowed && (
          <fieldset>
            <legend>{t("adapting")}</legend>
            <label className="inline-label">
              <input type="checkbox" checked={adapt} onChange={(event) => setAdapt(event.target.checked)} />{" "}
              {t("mayAdapt", { brand: boot().brand })}
            </label>
            <div className="entry-grid">
              <p>
                <label>
                  {t("lowest")}
                  <input
                    type="number"
                    min={plan.adapt_bounds[0]}
                    max={100}
                    value={low}
                    onChange={(event) => setLow(event.target.value)}
                  />
                </label>
              </p>
              <p>
                <label>
                  {t("highest")}
                  <input
                    type="number"
                    min={100}
                    max={plan.adapt_bounds[1]}
                    value={high}
                    onChange={(event) => setHigh(event.target.value)}
                  />
                </label>
              </p>
            </div>
            <p className="muted small">{t("adaptRules")}</p>
          </fieldset>
        )}
        <div className="entry-grid">
          <p>
            <label>
              {t("remindAt")}
              <input type="time" value={time} onChange={(event) => setTime(event.target.value)} />
            </label>
          </p>
          <FromFor span={span} onChange={setSpan} />
        </div>
        <p>
          <label>
            {t("note")}
            <input type="text" maxLength={1000} value={note} onChange={(event) => setNote(event.target.value)} />
          </label>
        </p>
        <button type="submit" disabled={busy}>
          {t("add")}
        </button>
      </form>
    </Fold>
  );
}
