// "Today at a glance" (Zielgruppen Z6, ADR-0128): the day, the medications of today, the last two weeks side by
// side. Short, few steps, and no rating of a medication: whether and how it works is for the person and their
// doctor, which the page says.
import { useQuery } from "@tanstack/react-query";
import { translator } from "../../app/i18n";
import { usePage } from "../../app/page";
import { glanceQuery } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function FocusPage() {
  const query = useQuery(glanceQuery());
  usePage(t("title"));
  const glance = query.data;
  return (
    <>
      <h1>{t("title")}</h1>
      {glance && <p className="lead-muted">{glance.day}</p>}
      {query.isError && (
        <p className="callout callout--problem" role="alert">
          {t("failed")}{" "}
          <button type="button" className="button-secondary button-small" onClick={() => void query.refetch()}>
            {t("retry")}
          </button>
        </p>
      )}
      {!glance && query.isPending && <p className="muted">{t("loading")}</p>}
      {glance && (
        <>
          <section className="diary-card" aria-labelledby="focus-day">
            <h2 id="focus-day">{t("yourDay")}</h2>
            {glance.items.length > 0 ? (
              <ul className="today-list">
                {glance.items.map((item, n) => (
                  // biome-ignore lint/suspicious/noArrayIndexKey: two entries of a day can read the same
                  <li key={`${item.time}-${item.title}-${n}`}>
                    <span className="plan-time">{item.time}</span>
                    <span>
                      {item.title}
                      {item.source && <span className="muted small"> · {item.source}</span>}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">{t("nothingPlanned")}</p>
            )}
            {glance.tasks && (
              <p className="small">
                {t("tasks")}: {glance.tasks}
              </p>
            )}
            <div className="today-actions">
              <a className="button-secondary button-small" href="/calendar/?view=day">
                {t("calendar")}
              </a>
              <a className="button-secondary button-small" href="/mind/diary/">
                {t("diary")}
              </a>
            </div>
          </section>
          <section className="diary-card" aria-labelledby="focus-meds">
            <h2 id="focus-meds">{t("medsToday")}</h2>
            {glance.meds.length > 0 ? (
              <>
                <ul className="compact-list">
                  {glance.meds.map((med) => (
                    <li key={med.label}>
                      <strong>{med.label}</strong>: {med.text}
                    </li>
                  ))}
                </ul>
                <a className="button-small" href="/medications/">
                  {t("noteIntake")}
                </a>
              </>
            ) : (
              <p>
                <a href="/medications/">{t("enterMeds")}</a>
              </p>
            )}
          </section>
          <section className="diary-card" aria-labelledby="focus-course">
            <h2 id="focus-course">{t("twoWeeks")}</h2>
            {/* biome-ignore lint/a11y/noNoninteractiveTabindex: a scrollable region must be reachable by keyboard (WCAG 2.1.1) */}
            <section className="table-scroll" tabIndex={0} aria-label={t("scrollable")}>
              <table>
                <thead>
                  <tr>
                    <th scope="col">{t("day")}</th>
                    <th scope="col">{t("taken")}</th>
                    <th scope="col" className="num">
                      {t("sleep")}
                    </th>
                    <th scope="col" className="num">
                      {t("resting")}
                    </th>
                    <th scope="col" className="num">
                      {t("mood")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {glance.course.map((row) => (
                    <tr key={row.day}>
                      <th scope="row">{row.day}</th>
                      <td className="small">{row.intakes}</td>
                      <td className="num">{row.sleep}</td>
                      <td className="num">{row.resting}</td>
                      <td className="num">{row.mood}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <p className="muted small">{t("sideBySide")}</p>
          </section>
          {glance.compare.length > 0 && (
            <section className="diary-card" aria-labelledby="focus-compare">
              <h2 id="focus-compare">{t("withWithout")}</h2>
              {glance.compare.map((med) => (
                <div key={med.label}>
                  <h3>{med.label}</h3>
                  <ul className="compact-list">
                    {med.rows.map((row) => (
                      <li key={row.text}>
                        {row.text} <span className="muted small">({row.days})</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
              <p className="muted small">{t("noAssessment")}</p>
            </section>
          )}
        </>
      )}
    </>
  );
}
