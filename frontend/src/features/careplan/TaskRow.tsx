// What one task is: title, when (the server's words), note, this week's amount of a training plan (ADR-0135),
// its exercises, how it went so far. Shown the same for suggestions, current and ended tasks.
import { translator } from "../../app/i18n";
import type { PlanTask } from "./api";
import { messages } from "./messages";

const t = translator(messages);

export function TaskRow({ task }: { task: PlanTask }) {
  return (
    <>
      <strong>{task.title}</strong>
      <span className="muted small">{task.meta}</span>
      {task.note && <span className="small">{task.note}</span>}
      {task.amount ? (
        <div className="plan-adapt small">
          {task.amount_suggested ? (
            <p>{task.amount}</p>
          ) : (
            <p>
              <strong>{task.amount}</strong>
              {task.reasons && ` · ${task.reasons}`}
            </p>
          )}
          {/* thoughts of self-harm pause the adapting: then the line to help, the server's own template */}
          {/* biome-ignore lint/security/noDangerouslySetInnerHtml: the server's own template, nothing a person typed */}
          {task.help && <div dangerouslySetInnerHTML={{ __html: task.help }} />}
        </div>
      ) : (
        task.adapt_stopped && <p className="small muted">{t("adaptStopped")}</p>
      )}
      {task.exercises.length > 0 && (
        <ul className="small exercise-list">
          {task.exercises.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      )}
      {task.progress && <span className="small">{task.progress}</span>}
      {task.feedback.length > 0 && (
        <table className="small plan-feedback-table">
          <caption className="visually-hidden">{t("sessionsWent")}</caption>
          <thead>
            <tr>
              <th scope="col">{t("session")}</th>
              <th scope="col" className="num">
                {t("effortShort")}
              </th>
              <th scope="col">{t("moodAfter")}</th>
            </tr>
          </thead>
          <tbody>
            {task.feedback.map((row) => (
              <tr key={row.day}>
                <td>{row.day}</td>
                <td className="num">{row.effort}</td>
                <td>{row.mood}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {task.history.length > 0 && (
        <details className="small">
          <summary>{t("amountByWeek")}</summary>
          <table className="small">
            <thead>
              <tr>
                <th scope="col">{t("week")}</th>
                <th scope="col" className="num">
                  %
                </th>
                <th scope="col">{t("why")}</th>
              </tr>
            </thead>
            <tbody>
              {task.history.map((week) => (
                <tr key={week.week}>
                  <td>{week.week}</td>
                  <td className="num">{week.level}</td>
                  <td>{week.why}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
      {task.replaces && <span className="small muted">{t("replaces")}</span>}
    </>
  );
}
