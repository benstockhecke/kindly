// The shift plan (Zielgruppen Z9, ADR-0131): a shift per day for three weeks, a rotation to fill in at once, and
// sleep and daylight per kind of shift. A shift read from the person's calendar is offered and marked; saving
// makes it their own.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { fillRotation, type Plan, planQuery, SHIFTS_KEY, saveShifts } from "./api";
import { messages } from "./messages";

const t = translator(messages);
type Run = (job: () => Promise<Outcome>) => void;

function Days({ plan, busy, run }: { plan: Plan; busy: boolean; run: Run }) {
  const [shifts, setShifts] = useState<Record<string, string>>(() =>
    Object.fromEntries(plan.days.map((day) => [day.day, day.shift])),
  );
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        run(() => saveShifts(shifts));
      }}
    >
      <div className="shift-grid">
        {plan.days.map((day) => (
          <label key={day.day} className={day.today ? "shift-day is-today" : "shift-day"}>
            <span>{day.label}</span>
            <select
              value={shifts[day.day] ?? ""}
              onChange={(event) => setShifts((before) => ({ ...before, [day.day]: event.target.value }))}
            >
              <option value="">–</option>
              {plan.shifts.map((kind) => (
                <option key={kind.key} value={kind.key}>
                  {kind.label}
                </option>
              ))}
            </select>
            {day.calendar && <small className="muted">{t("fromCalendar")}</small>}
          </label>
        ))}
      </div>
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

function Rotation({ plan, busy, run }: { plan: Plan; busy: boolean; run: Run }) {
  const [pattern, setPattern] = useState("");
  const [start, setStart] = useState(plan.today);
  const [weeks, setWeeks] = useState("4");
  return (
    <form
      className="editor-grid"
      onSubmit={(event) => {
        event.preventDefault();
        run(() => fillRotation(pattern, start, Number(weeks) || 4));
      }}
    >
      <p>
        <label htmlFor="r-pattern">{t("pattern")}</label>
        <input
          type="text"
          id="r-pattern"
          maxLength={56}
          placeholder="FFSSNN--"
          autoCapitalize="characters"
          value={pattern}
          onChange={(event) => setPattern(event.target.value)}
        />
      </p>
      <p>
        <label htmlFor="r-start">{t("from")}</label>
        <input type="date" id="r-start" value={start} onChange={(event) => setStart(event.target.value)} />
      </p>
      <p>
        <label htmlFor="r-weeks">{t("weeks")}</label>
        <input
          type="number"
          id="r-weeks"
          min={1}
          max={17}
          value={weeks}
          onChange={(event) => setWeeks(event.target.value)}
        />
      </p>
      <p>
        <button type="submit" className="button-secondary" disabled={busy}>
          {t("fillIn")}
        </button>
      </p>
    </form>
  );
}

export function ShiftsPage() {
  const client = useQueryClient();
  const query = useQuery(planQuery());
  usePage(t("title"));
  const [version, setVersion] = useState(0); // the days start anew from what is stored
  const save = useMutation({
    mutationFn: (job: () => Promise<Outcome>) => job(),
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: SHIFTS_KEY });
      if (outcome.saved) setVersion((n) => n + 1); // refused: what was typed stays (request, 2026-12-13
    },
  });
  const run: Run = (job) => save.mutate(job);
  const plan = query.data;
  return (
    <>
      <h1>{t("title")}</h1>
      <p className="lead-muted">{t("lead")}</p>
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!plan && query.isPending && <p className="muted">{t("loading")}</p>}
      <Said outcome={save.data} />
      {save.isError && (
        <p className="note" role="alert">
          {t("notSaved")}
        </p>
      )}
      {plan && (
        <>
          <section className="diary-card" aria-labelledby="shift-days">
            <h2 id="shift-days">{t("threeWeeks")}</h2>
            <Days key={version} plan={plan} busy={save.isPending} run={run} />
          </section>
          <section className="diary-card" aria-labelledby="shift-rotation">
            <h2 id="shift-rotation">{t("rotation")}</h2>
            <Rotation plan={plan} busy={save.isPending} run={run} />
          </section>
          {plan.per_shift.length > 0 && (
            <section className="diary-card" aria-labelledby="shift-values">
              <h2 id="shift-values">{t("perShift")}</h2>
              {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
              <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
                <table>
                  <thead>
                    <tr>
                      <th scope="col">{t("shift")}</th>
                      <th scope="col" className="num">
                        {t("days")}
                      </th>
                      <th scope="col" className="num">
                        {t("sleepAfter")}
                      </th>
                      <th scope="col" className="num">
                        {t("sunshine")}
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {plan.per_shift.map((row) => (
                      <tr key={row.label}>
                        <th scope="row">{row.label}</th>
                        <td className="num">{row.days}</td>
                        <td className="num">{row.sleep}</td>
                        <td className="num">{row.sunshine}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
              <p className="muted small">{t("means")}</p>
            </section>
          )}
        </>
      )}
    </>
  );
}
