// The headache diary (Zielgruppen Z3, ADR-0125): an entry per attack, the months counted plainly as doctors ask,
// the last two weeks. No assessment and no forecast; a pattern around the attacks, where the server names one,
// is a pattern in the person's own data and is said to be no cause.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useId, useState } from "react";
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { type Outcome, Said } from "../../ui/Said";
import { type AttackIn, addAttack, type Diary, diaryQuery, HEADACHE_KEY, markFree, removeAttack } from "./api";
import { messages } from "./messages";

const t = translator(messages);

function AttackForm({ diary, busy, onSave }: { diary: Diary; busy: boolean; onSave: (body: AttackIn) => void }) {
  const id = useId();
  const [values, setValues] = useState<AttackIn>({
    day: diary.day,
    start: "",
    hours: "",
    strength: "",
    kind: "unsure",
    symptoms: [],
    med: "",
    effect: "",
  });
  const set = <K extends keyof AttackIn>(key: K, value: AttackIn[K]) =>
    setValues((before) => ({ ...before, [key]: value }));
  return (
    <form
      className="attack-form"
      onSubmit={(event) => {
        event.preventDefault();
        onSave(values);
      }}
    >
      <div className="editor-grid">
        <p>
          <label htmlFor={`${id}-day`}>{t("day")}</label>
          <input
            type="date"
            id={`${id}-day`}
            max={diary.today}
            value={values.day}
            onChange={(event) => set("day", event.target.value)}
          />
        </p>
        <p>
          <label htmlFor={`${id}-start`}>{t("start")}</label>
          <input
            type="time"
            id={`${id}-start`}
            value={values.start}
            onChange={(event) => set("start", event.target.value)}
          />
        </p>
        <p>
          <label htmlFor={`${id}-hours`}>{t("hours")}</label>
          <input
            type="number"
            id={`${id}-hours`}
            min={0}
            max={72}
            step={0.5}
            inputMode="decimal"
            value={values.hours}
            onChange={(event) => set("hours", event.target.value)}
          />
        </p>
        <p>
          <label htmlFor={`${id}-strength`}>{t("strength")}</label>
          <input
            type="number"
            id={`${id}-strength`}
            min={0}
            max={10}
            step={1}
            inputMode="numeric"
            required
            value={values.strength}
            onChange={(event) => set("strength", event.target.value)}
          />
        </p>
      </div>
      <fieldset className="choice-row">
        <legend>{t("whatLike")}</legend>
        {diary.kinds.map((kind) => (
          <label key={kind.key} className="inline-label">
            <input
              type="radio"
              name={`${id}-kind`}
              checked={values.kind === kind.key}
              onChange={() => set("kind", kind.key)}
            />{" "}
            {kind.label}{" "}
          </label>
        ))}
      </fieldset>
      <fieldset className="choice-row">
        <legend>{t("withIt")}</legend>
        {diary.symptoms.map((symptom) => (
          <label key={symptom.key} className="inline-label">
            <input
              type="checkbox"
              checked={values.symptoms.includes(symptom.key)}
              onChange={(event) =>
                set(
                  "symptoms",
                  event.target.checked
                    ? [...values.symptoms, symptom.key]
                    : values.symptoms.filter((key) => key !== symptom.key),
                )
              }
            />{" "}
            {symptom.label}{" "}
          </label>
        ))}
      </fieldset>
      <div className="editor-grid">
        <p>
          <label htmlFor={`${id}-med`}>{t("acute")}</label>
          <select id={`${id}-med`} value={values.med} onChange={(event) => set("med", event.target.value)}>
            <option value="">{t("none")}</option>
            {diary.meds.map((med) => (
              <option key={med.key} value={med.key}>
                {med.label}
              </option>
            ))}
            <option value="other">{t("another")}</option>
          </select>
          {diary.meds.length === 0 && (
            <small className="muted">
              {t("medsHint")} <a href="/medications/">{t("medPlan")}</a>
            </small>
          )}
        </p>
        <p>
          <label htmlFor={`${id}-effect`}>{t("howWorked")}</label>
          <select id={`${id}-effect`} value={values.effect} onChange={(event) => set("effect", event.target.value)}>
            <option value="">–</option>
            {diary.effects.map((effect) => (
              <option key={effect.key} value={effect.key}>
                {effect.label}
              </option>
            ))}
          </select>
        </p>
      </div>
      <button type="submit" disabled={busy}>
        {t("save")}
      </button>
    </form>
  );
}

export function HeadachePage({ d }: { d: string }) {
  const client = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery(diaryQuery(d));
  usePage(t("title"));
  const [version, setVersion] = useState(0); // the form starts anew after an attack was noted
  const save = useMutation({
    mutationFn: (job: { send: () => Promise<Outcome>; day?: string }) => job.send(),
    onSuccess: async (outcome, job) => {
      await client.invalidateQueries({ queryKey: HEADACHE_KEY });
      if (!outcome.saved || !job.day) return;
      setVersion((n) => n + 1);
      await navigate({ to: "/headache/", search: { d: job.day } }); // the day the attack was on
    },
  });
  const diary = query.data;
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
      {!diary && query.isPending && <p className="muted">{t("loading")}</p>}
      {diary && (
        <>
          <section className="diary-card" aria-labelledby="attack-new">
            <h2 id="attack-new">{t("noteAttack")}</h2>
            <Said outcome={save.data} />
            {save.isError && (
              <p className="note" role="alert">
                {t("notSaved")}
              </p>
            )}
            {diary.attacks.length === 0 &&
              (diary.free ? (
                <p className="callout">
                  {diary.day_title ? t("freeOn", { day: diary.day_title }) : t("freeToday")}{" "}
                  <button
                    type="button"
                    className="button-secondary button-small"
                    disabled={save.isPending}
                    onClick={() => save.mutate({ send: () => markFree(diary.day, false) })}
                  >
                    {t("takeBack")}
                  </button>
                </p>
              ) : (
                <p>
                  <button
                    type="button"
                    className="button-secondary"
                    disabled={save.isPending}
                    onClick={() => save.mutate({ send: () => markFree(diary.day, true) })}
                  >
                    {diary.day_title ? t("noHeadacheOn", { day: diary.day_title }) : t("noHeadacheToday")}
                  </button>{" "}
                  <span className="muted small">{t("whyFree")}</span>
                </p>
              ))}
            <AttackForm
              key={`${version}-${diary.day}`}
              diary={diary}
              busy={save.isPending}
              onSave={(body) => save.mutate({ send: () => addAttack(body), day: body.day })}
            />
            {diary.attacks.length > 0 && (
              <>
                <h3>{diary.day_title || t("today")}</h3>
                <ul className="compact-list">
                  {diary.attacks.map((attack, n) => (
                    // biome-ignore lint/suspicious/noArrayIndexKey: an attack of a day is its place in the day's list
                    <li key={`${attack}-${n}`}>
                      {attack}{" "}
                      <button
                        type="button"
                        className="link-button"
                        aria-label={t("removeNamed", { what: attack })}
                        disabled={save.isPending}
                        onClick={() => save.mutate({ send: () => removeAttack(diary.day, n) })}
                      >
                        {t("remove")}
                      </button>
                    </li>
                  ))}
                </ul>
              </>
            )}
          </section>
          <section className="diary-card" aria-labelledby="attack-months">
            <h2 id="attack-months">{t("months")}</h2>
            {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
            <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{t("month")}</th>
                    <th scope="col" className="num">
                      {t("attacks")}
                    </th>
                    <th scope="col" className="num">
                      {t("headacheDays")}
                    </th>
                    <th scope="col" className="num">
                      {t("acuteDays")}
                    </th>
                    <th scope="col" className="num">
                      {t("meanStrength")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {diary.months.map((month) => (
                    <tr key={month.month}>
                      <th scope="row">{month.month}</th>
                      <td className="num">{month.attacks}</td>
                      <td className="num">{month.days}</td>
                      <td className="num">{month.acute_days}</td>
                      <td className="num">{month.strength}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <p className="muted small">{t("doctorsAsk")}</p>
          </section>
          {diary.recent.length > 0 && (
            <section className="diary-card" aria-labelledby="attack-recent">
              <h2 id="attack-recent">{t("twoWeeks")}</h2>
              <ul className="compact-list">
                {diary.recent.map((attack, n) => (
                  // biome-ignore lint/suspicious/noArrayIndexKey: two attacks of a day can read the same
                  <li key={`${attack.day}-${n}`}>
                    <strong>{attack.day}</strong>
                    {attack.text}
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section className="diary-card" aria-labelledby="attack-around">
            <h2 id="attack-around">{t("around")}</h2>
            {diary.hints.length > 0 ? (
              <>
                <ul className="compact-list">
                  {diary.hints.map((hint) => (
                    <li key={hint}>{hint}</li>
                  ))}
                </ul>
                <p className="muted small">{t("pattern")}</p>
              </>
            ) : (
              <p>
                {t("onAnalyses", { brand: boot().brand })} <a href="/analysis/">{t("toAnalyses")}</a>
              </p>
            )}
          </section>
        </>
      )}
    </>
  );
}
