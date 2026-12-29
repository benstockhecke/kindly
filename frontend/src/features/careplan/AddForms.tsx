// Adding to the plan (ADR-0051): a task, measuring a value for a while, a questionnaire at intervals; the
// training plan has its own file. The server checks every form and says what is missing.
import { useState } from "react";
import { translator } from "../../app/i18n";
import type { CarePlan, PlanTaskIn } from "./api";
import { Fold, FromFor, Weekdays } from "./fields";
import { messages } from "./messages";
import { TrainingForm } from "./TrainingForm";

const t = translator(messages);
export type Add = (body: Partial<PlanTaskIn> & Pick<PlanTaskIn, "kind">) => void;
interface FormProps {
  plan: CarePlan;
  add: Add;
  busy: boolean;
}

function TaskForm({ plan, add, busy }: FormProps) {
  const [title, setTitle] = useState("");
  const [note, setNote] = useState("");
  const [weekdays, setWeekdays] = useState<number[]>([]);
  const [time, setTime] = useState("18:00");
  const [span, setSpan] = useState({ start: plan.today, days: "" });
  return (
    <Fold name={t("aTask")} hint={t("aTaskHint")}>
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          add({ kind: "homework", title, note, weekdays, times: [time], ...span });
        }}
      >
        <p>
          <label>
            {t("what")}
            <input
              type="text"
              maxLength={200}
              required
              value={title}
              onChange={(event) => setTitle(event.target.value)}
            />
          </label>
        </p>
        <p>
          <label>
            {t("note")}
            <input type="text" maxLength={1000} value={note} onChange={(event) => setNote(event.target.value)} />
          </label>
        </p>
        <Weekdays plan={plan} chosen={weekdays} onChange={setWeekdays} />
        <div className="entry-grid">
          <p>
            <label>
              {t("remindAt")}
              <input type="time" value={time} onChange={(event) => setTime(event.target.value)} />
            </label>
          </p>
          <FromFor span={span} onChange={setSpan} />
        </div>
        <button type="submit" disabled={busy}>
          {t("add")}
        </button>
      </form>
    </Fold>
  );
}

function MeasureForm({ plan, add, busy }: FormProps) {
  const [concept, setConcept] = useState(plan.measurable[0]?.key ?? "");
  const [times, setTimes] = useState(["08:00", "20:00", ""]);
  const [span, setSpan] = useState({ start: plan.today, days: "14" });
  const [note, setNote] = useState("");
  return (
    <Fold name={t("measuring")} hint={t("measuringHint")}>
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          add({ kind: "measure", concept, times: times.filter(Boolean), note, ...span });
        }}
      >
        <p>
          <label>
            {t("whatMeasure")}
            <select value={concept} onChange={(event) => setConcept(event.target.value)}>
              {plan.measurable.map((choice) => (
                <option key={choice.key} value={choice.key}>
                  {choice.label}
                </option>
              ))}
            </select>
          </label>
        </p>
        <fieldset>
          <legend>{t("times")}</legend>
          <span className="time-span">
            {times.map((time, n) => (
              <input
                // biome-ignore lint/suspicious/noArrayIndexKey: three fixed fields
                key={n}
                type="time"
                aria-label={t("time")}
                value={time}
                onChange={(event) =>
                  setTimes((before) => before.map((old, at) => (at === n ? event.target.value : old)))
                }
              />
            ))}
          </span>
        </fieldset>
        <div className="entry-grid">
          <FromFor span={span} onChange={setSpan} optional={false} />
        </div>
        <p>
          <label>
            {t("note")}
            <input
              type="text"
              maxLength={1000}
              placeholder={t("measureNote")}
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
          </label>
        </p>
        <button type="submit" disabled={busy}>
          {t("add")}
        </button>
      </form>
    </Fold>
  );
}

function QuestionnaireForm({ plan, add, busy }: FormProps) {
  const [key, setKey] = useState(plan.instruments[0]?.key ?? "");
  const [every, setEvery] = useState("14");
  const [span, setSpan] = useState({ start: plan.today, days: "" });
  return (
    <Fold name={t("questionnaire")} hint={t("questionnaireHint")}>
      <form
        className="plan-add"
        onSubmit={(event) => {
          event.preventDefault();
          add({ kind: "questionnaire", key, every, ...span });
        }}
      >
        <p>
          <label>
            {t("which")}
            <select value={key} onChange={(event) => setKey(event.target.value)}>
              {plan.instruments.map((choice) => (
                <option key={choice.key} value={choice.key}>
                  {choice.label}
                </option>
              ))}
            </select>
          </label>
        </p>
        <div className="entry-grid">
          <p>
            <label>
              {t("howOften")}
              <select value={every} onChange={(event) => setEvery(event.target.value)}>
                <option value="7">{t("everyWeek")}</option>
                <option value="14">{t("everyTwoWeeks")}</option>
                <option value="30">{t("everyMonth")}</option>
              </select>
            </label>
          </p>
          <FromFor span={span} onChange={setSpan} />
        </div>
        <button type="submit" disabled={busy}>
          {t("add")}
        </button>
      </form>
    </Fold>
  );
}

export function AddForms(props: FormProps) {
  return (
    <div className="task-forms">
      <TaskForm {...props} />
      <MeasureForm {...props} />
      <TrainingForm {...props} />
      <QuestionnaireForm {...props} />
    </div>
  );
}
