// Blood pressure (ADR-0068): a measurement morning or evening, twice; the last seven days with the average as
// the guidelines count it (without the first day), and the last weeks. kindly does not judge the values: what
// counts as raised is said as what the guidelines say, with the advice to talk to a doctor.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { Said } from "../../ui/Said";
import { type PressureData, type PressureIn, pressureQuery, SELFCARE_KEY, savePressure } from "./api";
import { messages } from "./messages";
import { Choice, NotSaved, Presets, State } from "./parts";

const t = translator(messages);

function Measure({ page, busy, onSave }: { page: PressureData; busy: boolean; onSave: (body: PressureIn) => void }) {
  const [values, setValues] = useState<PressureIn>({
    slot: page.slot,
    day: page.today,
    sys1: "",
    dia1: "",
    sys2: "",
    dia2: "",
  });
  const set = (key: keyof PressureIn, value: string) => setValues((before) => ({ ...before, [key]: value }));
  const reading = (
    key: "sys1" | "dia1" | "sys2" | "dia2",
    label: string,
    low: number,
    high: number,
    required = false,
  ) => (
    <p>
      <label htmlFor={`b-${key}`}>{label}</label>
      <input
        type="number"
        id={`b-${key}`}
        min={low}
        max={high}
        inputMode="numeric"
        required={required}
        value={values[key]}
        onChange={(event) => set(key, event.target.value)}
      />
    </p>
  );
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values);
      }}
    >
      <Choice
        legend={t("when")}
        name="b-slot"
        options={[
          { value: "morning", label: t("inMorning") },
          { value: "evening", label: t("inEvening") },
        ]}
        value={values.slot}
        onChange={(slot) => set("slot", slot)}
      />
      <div className="bp-readings">
        {reading("sys1", t("upper1"), 50, 260, true)}
        {reading("dia1", t("lower1"), 30, 160, true)}
        {reading("sys2", t("upper2"), 50, 260)}
        {reading("dia2", t("lower2"), 30, 160)}
      </div>
      <details className="more-entry">
        <summary className="small">{t("anotherDay")}</summary>
        <p>
          <label htmlFor="pressure-day">{t("day")}</label>
          <input
            type="date"
            id="pressure-day"
            max={page.today}
            value={values.day}
            onChange={(event) => set("day", event.target.value)}
          />
        </p>
      </details>
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function PressurePage() {
  const client = useQueryClient();
  const query = useQuery(pressureQuery());
  usePage(t("pressure"));
  const [version, setVersion] = useState(0); // the form starts anew after a measurement
  const save = useMutation({
    mutationFn: savePressure,
    onSuccess: async (outcome) => {
      await client.invalidateQueries({ queryKey: SELFCARE_KEY });
      if (outcome.saved) setVersion((n) => n + 1);
    },
  });
  const page = query.data;
  return (
    <>
      <h1>{t("pressure")}</h1>
      <State query={query} />
      {page && (
        <>
          <section className="diary-card" id="measure">
            <h2>{t("enterMeasurement")}</h2>
            <Said outcome={save.data} />
            <NotSaved failed={save.isError} />
            <Measure key={version} page={page} busy={save.isPending} onSave={save.mutate} />
            <details className="more-info">
              <summary>{t("howToMeasure")}</summary>
              <p className="muted small">{t("measuring")}</p>
            </details>
          </section>
          <section className="diary-card">
            <h2>{t("sevenDays")}</h2>
            {page.average ? (
              <>
                <p>
                  <span className="bp-average">{page.average}</span> mmHg{" "}
                  <span className="muted small">{page.average_note}</span>
                </p>
                {page.morning && page.evening && (
                  <p className="small">
                    {t("morning")} {page.morning} · {t("evening")} {page.evening}
                  </p>
                )}
                {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
                <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
                  <table className="bp-table small">
                    <thead>
                      <tr>
                        <th />
                        {page.days.map((day, n) => (
                          // biome-ignore lint/suspicious/noArrayIndexKey: seven days in their order
                          <th key={n} scope="col">
                            {day.day}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {(["morning", "evening"] as const).map((slot) => (
                        <tr key={slot}>
                          <th scope="row">{t(slot)}</th>
                          {page.days.map((day, n) => (
                            // biome-ignore lint/suspicious/noArrayIndexKey: seven days in their order
                            <td key={n}>{day[slot] || <span className="muted">–</span>}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </section>
              </>
            ) : (
              <p className="muted">{t("noReadings")}</p>
            )}
            <details className="more-info">
              <summary>{t("goodToKnow")}</summary>
              <p className="muted small">{t(page.threshold ? "guideline" : "notJudged", { brand: boot().brand })}</p>
            </details>
          </section>
          {page.weeks.length > 1 && (
            <details className="diary-card">
              <summary>
                <span className="h2-like">{t("lastWeeks")}</span>
              </summary>
              <ul className="plain-list">
                {page.weeks.map((week) => (
                  <li key={week.span}>
                    {week.span}: <strong>{week.value}</strong> <span className="muted small">{week.readings}</span>
                  </li>
                ))}
              </ul>
            </details>
          )}
          <Presets presets={page.presets} />
        </>
      )}
    </>
  );
}
