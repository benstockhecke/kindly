// The other two tabs of the menopause page (ADR-0062): "Evaluation" (the person's days with and without a
// possible trigger, their course since a new medication, ready-made self-experiments) and "Heart and mood" (own
// values without assessment, a suggestion for the week plan, monthly questionnaires). What came together is
// never said to be a cause.
import { boot } from "../../app/boot";
import { translator } from "../../app/i18n";
import type { Body, Insight } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function InsightTab({ insight }: { insight: Insight }) {
  const brand = { brand: boot().brand };
  return (
    <>
      <section className="diary-card">
        <h2>{t("daysCompared")}</h2>
        {insight.trigger_days.length > 0 && (
          <>
            <p className="small">{t("perDay")}</p>
            {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
            <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
              <table className="compare-table">
                <thead>
                  <tr>
                    <th scope="col">
                      <span className="visually-hidden">{t("possibleTrigger")}</span>
                    </th>
                    <th scope="col" className="num">
                      {t("withIt")}
                    </th>
                    <th scope="col" className="num">
                      {t("without")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {insight.trigger_days.map((row) => (
                    <tr key={row.label}>
                      <td>{row.label}</td>
                      <td className="num">{row.on_days}</td>
                      <td className="num">{row.other_days}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <p className="muted small">{t("cameTogether")}</p>
          </>
        )}
        {insight.since_meds.map((med) => (
          <div key={med.title}>
            <h3>{med.title}</h3>
            <ul className="compact-list">
              {med.rows.map((row) => (
                <li key={row.text}>
                  {row.text} · {row.clear ? <strong>{row.verdict}</strong> : row.verdict}
                </li>
              ))}
            </ul>
          </div>
        ))}
        {insight.since_meds.length > 0 && <p className="muted small">{t("ownEntries")}</p>}
        {insight.trigger_days.length === 0 && insight.since_meds.length === 0 && (
          <p className="muted">{t("afterWeeks")}</p>
        )}
        <p className="small">
          <a href="/questionnaires/mrs/">{t("fillMrs")}</a> · <span className="muted">{t("wholePicture")}</span>
        </p>
      </section>
      {insight.presets.length > 0 && (
        <section className="diary-card">
          <h2>{t("findOut")}</h2>
          <p className="muted small">{t("tryTwoWeeks", brand)}</p>
          <p className="preset-line">
            {insight.presets.map((preset) => (
              <span key={preset.href}>
                <a className="chip" href={preset.href}>
                  {preset.label}
                </a>{" "}
              </span>
            ))}
          </p>
        </section>
      )}
    </>
  );
}

export function BodyTab({
  body,
  busy,
  onStrength,
  onRemind,
}: {
  body: Body;
  busy: boolean;
  onStrength: () => void;
  onRemind: (key: string, on: boolean) => void;
}) {
  return (
    <>
      <section className="diary-card">
        <h2>{t("heartAndBones")}</h2>
        <ul className="compact-list">
          <li>{body.strength || <span className="muted">{t("noTrainings")}</span>}</li>
          <li>{body.pressure || <a href="/values/own/?open=vitals#area-vitals">{t("enterPressure")}</a>}</li>
          {body.lab.map((line) => (
            <li key={line}>{line}</li>
          ))}
          {body.lab.length === 0 && body.lab_on && (
            <li>
              <a href="/values/lab/">{t("enterCholesterol")}</a>
            </li>
          )}
        </ul>
        {body.strength_offer ? (
          <div className="inline-form">
            {/* Zielgruppen Z1: a suggestion, never a duty */}
            <p className="small">{t("strengthOffer")}</p>
            <button type="button" className="button-secondary button-small" disabled={busy} onClick={onStrength}>
              {t("suggestIt")}
            </button>
          </div>
        ) : (
          <p className="small">
            <a href="/calendar/">{t("toWeekPlan")}</a>
          </p>
        )}
        <details className="more-info">
          <summary>{t("whyValues")}</summary>
          <p className="small">{t("afterMenopause")}</p>
          <p className="muted small">{t("noAssessment")}</p>
        </details>
      </section>
      {body.reminders.length > 0 && (
        <section className="diary-card">
          <h2>{t("moodAndSleep")}</h2>
          <div className="reminder-pick">
            {body.reminders.map((reminder) =>
              reminder.on ? (
                <p key={reminder.key}>
                  <span>{t("reminderOn", { name: reminder.name })}</span>{" "}
                  <button
                    type="button"
                    className="link-button"
                    aria-label={t("switchOffNamed", { name: reminder.name })}
                    disabled={busy}
                    onClick={() => onRemind(reminder.key, false)}
                  >
                    {t("switchOff")}
                  </button>
                </p>
              ) : (
                <p key={reminder.key}>
                  <button
                    type="button"
                    className="button-secondary button-small"
                    disabled={busy}
                    onClick={() => onRemind(reminder.key, true)}
                  >
                    {t("remindOf", { name: reminder.name })}
                  </button>
                </p>
              ),
            )}
          </div>
          <details className="more-info">
            <summary>{t("why")}</summary>
            <p className="small">{t("lowMoods")}</p>
            <p className="muted small">{t("monthly", { brand: boot().brand })}</p>
          </details>
        </section>
      )}
    </>
  );
}
